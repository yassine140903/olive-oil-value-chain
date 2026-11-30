"""M6 (D29) tests of the Dagster pipeline. Offline: they read the project's data/raw/ and write only to a temp copy.

    uv run pytest                 # about 1 minute: the graph runs twice on copies of the raw layer

What they prove: the graph is wired as designed, a full run on a copy rebuilds marts identical to the ones Power BI reads,
the D26 reconciliation and the expected values still hold, a tampered raw file stops dbt, the sensor reacts to a new raw
run, and docs/LINEAGE.md matches the code.
"""

import gzip
import os
import shutil

import dagster as dg
import duckdb
import pytest

from oliveoil.client import PROJECT_ROOT
from oliveoil.orchestrate import definitions as d
from oliveoil.orchestrate import lineage

RAW = PROJECT_ROOT / "data" / "raw"
MARTS = PROJECT_ROOT / "data" / "marts"
pytestmark = pytest.mark.skipif(not (RAW / "comtrade").is_dir(), reason="needs the landed raw layer in data/raw/")

PASS_THROUGH_VIEWS = {"stg_comtrade_world_raw", "stg_comtrade_bilateral_raw"}   # every raw row as reported: no grain
KNOWN_WARNINGS = {   # D16: HS4 weight above the HS6 weight sum, reported as warnings (severity warn), not errors
    "hs4_hs6_issue_int_trade_world_hs4_recon_hs4_weight_above_hs6",
    "hs4_hs6_issue_int_trade_bilateral_hs4_recon_hs4_weight_above_hs6",
}


def copy_raw(root):
    shutil.copytree(RAW, root / "data" / "raw")
    return root


def run_pipeline(root) -> dg.ExecuteInProcessResult:
    saved = os.environ.get("OLIVEOIL_WAREHOUSE")
    try:
        job = d.make_definitions(root).resolve_job_def("build_pipeline")
        return job.execute_in_process(instance=dg.DagsterInstance.ephemeral(), raise_on_error=False)
    finally:
        if saved is None:
            os.environ.pop("OLIVEOIL_WAREHOUSE", None)
        else:
            os.environ["OLIVEOIL_WAREHOUSE"] = saved


@pytest.fixture(scope="session")
def full_run(tmp_path_factory):
    root = copy_raw(tmp_path_factory.mktemp("full"))
    return root, run_pipeline(root)


def checks_by_name(result) -> dict[str, dg.AssetCheckEvaluation]:
    return {e.check_name: e for e in result.get_asset_check_evaluations()}


# --- wiring ------------------------------------------------------------------------------------------------------------

def test_graph_wiring():
    graph = d.defs.resolve_asset_graph()
    parents = {n.key.to_user_string(): {k.to_user_string() for k in n.parent_keys} for n in graph.asset_nodes}
    external = {n.key.to_user_string() for n in graph.asset_nodes if not n.is_materializable}

    assert external == {"raw/comtrade", "raw/ioc", "raw/reference", "powerbi/olive_oil_trade"}
    assert parents["comtrade_raw_gate"] == {"raw/comtrade"}
    assert parents["stg_comtrade_manifest"] == {"comtrade_raw_gate"}
    assert parents["stg_reference_reporters"] == {"comtrade_raw_gate", "raw/reference"}
    assert parents["ioc_balance_versions"] == {"raw/ioc"}
    marts = {"fact_trade_world", "fact_trade_bilateral", "dim_country", "dim_commodity", "dim_flow"}
    assert parents["powerbi_expected_values"] == marts | {"ioc_balance_versions"}
    assert parents["powerbi/olive_oil_trade"] == marts | {"ioc_balance_versions"}
    d.defs.resolve_job_def("build_pipeline")


def test_every_dbt_model_is_tested():
    """Brief §2.3: grain and keys tested on every model. The two pass-through raw views are the stated exception."""
    graph = d.defs.resolve_asset_graph()
    tested = {k.asset_key.to_user_string() for k in graph.asset_check_keys}
    models = {n.key.to_user_string() for n in graph.asset_nodes if (n.group_name or "").startswith("dbt_")
              and n.group_name != "dbt_seeds"}
    assert len(models) == 14            # 7 staging, 2 intermediate, 5 marts
    assert models - tested == PASS_THROUGH_VIEWS


def test_lineage_doc_is_current():
    text = lineage.DOC.read_text(encoding="utf-8")
    assert lineage.updated_doc(text, lineage.mermaid(d.defs)) == text, "run: uv run python -m oliveoil.orchestrate.lineage --write"


# --- sensor ------------------------------------------------------------------------------------------------------------

def test_sensor_runs_only_for_a_new_raw_run(tmp_path):
    (tmp_path / "data" / "raw" / "comtrade" / "run=20261119T000000Z").mkdir(parents=True)
    paths = d.PipelinePaths(data_root=str(tmp_path))

    first = d.new_raw_run_sensor(dg.build_sensor_context(resources={"paths": paths}))
    assert not first.run_requests and first.cursor

    same = d.new_raw_run_sensor(dg.build_sensor_context(cursor=first.cursor, resources={"paths": paths}))
    assert not same.run_requests

    (tmp_path / "data" / "raw" / "ioc" / "run=20261201T000000Z").mkdir(parents=True)
    new = d.new_raw_run_sensor(dg.build_sensor_context(cursor=same.cursor, resources={"paths": paths}))
    assert len(new.run_requests) == 1
    assert new.run_requests[0].tags["new_raw_runs"] == "ioc/run=20261201T000000Z"


# --- full run on a copy ------------------------------------------------------------------------------------------------

def test_full_run_succeeds(full_run):
    _, result = full_run
    assert result.success
    failed = {e.check_name for e in result.get_asset_check_evaluations() if not e.passed}
    assert failed == KNOWN_WARNINGS
    for name in KNOWN_WARNINGS:
        assert checks_by_name(result)[name].severity == dg.AssetCheckSeverity.WARN


@pytest.mark.parametrize("mart", sorted(p.name for p in MARTS.glob("*.parquet")))
def test_marts_identical_to_the_ones_power_bi_reads(full_run, mart):
    root, _ = full_run
    new, current = (root / "data" / "marts" / mart).as_posix(), (MARTS / mart).as_posix()
    con = duckdb.connect()
    assert con.execute(f"select count(*) from '{new}'").fetchone() == con.execute(f"select count(*) from '{current}'").fetchone()
    for a, b in ((new, current), (current, new)):
        assert con.execute(f"select count(*) from (select * from '{a}' except all select * from '{b}')").fetchone()[0] == 0


def test_reconciliation_and_reference(full_run):
    _, result = full_run
    checks = checks_by_name(result)
    rec = checks["d26_reconciliation_within_tolerance"]
    assert rec.passed
    assert rec.metadata["difference_pct"].value == pytest.approx(-3.7, abs=0.05)    # D27: -3.7%
    assert checks["matches_powerbi_reference"].passed


def test_docs_site_written(full_run):
    root, _ = full_run
    page = root / "data" / "reports" / "dbt_docs" / "static_index.html"
    assert page.is_file() and "fact_trade_world" in page.read_text(encoding="utf-8", errors="ignore")


# --- failure path ------------------------------------------------------------------------------------------------------

def test_tampered_raw_file_stops_dbt(tmp_path):
    root = copy_raw(tmp_path)
    victim = next((root / "data" / "raw" / "comtrade").rglob("response.json.gz"))
    victim.write_bytes(gzip.compress(b'{"data": []}'))       # valid gzip, wrong hash and row count

    result = run_pipeline(root)
    assert not result.success
    failed_steps = {e.step_key for e in result.all_events if e.event_type == dg.DagsterEventType.STEP_FAILURE}
    assert failed_steps == {"comtrade_raw_gate"}
    assert not (root / "data" / "warehouse.duckdb").exists()             # dbt never started
    assert not (root / "data" / "marts" / "fact_trade_world.parquet").exists()
