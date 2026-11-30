"""Dagster asset graph of the pipeline (M6, D29).

    uv run dagster dev                                   # UI on http://localhost:3000 (lineage, runs, checks)
    uv run dagster job execute -m oliveoil.orchestrate.definitions -j build_pipeline

What the graph holds, upstream to downstream:
  raw/comtrade, raw/ioc, raw/reference   external assets: landed by `python -m oliveoil.pull` and by hand (IOC files).
                                         Dagster never calls the Comtrade API (free quota; the raw layer is immutable, D4).
  comtrade_raw_gate                      the build.py guards: every manifest verified, every planned request has a file.
  ioc_balance_versions                   oliveoil.ioc: PDF and XLS parsing with its own guards -> Parquet.
  dbt models and seeds                   `dbt build`; every dbt test is an asset check (the IOC source tests too).
  powerbi_expected_values                powerbi/reference/expected.sql over the marts. Two checks: the D26 reconciliation
                                         (+/-10%, blocking) and "the numbers the .pbix was checked against did not move".
  dbt_docs_site                          `dbt docs generate --static`: one HTML file with the dbt lineage and column docs.
  powerbi/olive_oil_trade                external: the .pbix, refreshed by hand in Power BI Desktop (lineage only).

The same steps run without Dagster with `python -m oliveoil.build` (guards, IOC, dbt). Nothing here writes to data/raw/.
All paths come from the `paths` resource (default: the project), so a test can run the whole graph on a copy.
"""


import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
from typing import Any, Mapping

import dagster as dg
from dagster_dbt import DagsterDbtTranslator, DagsterDbtTranslatorSettings, DbtCliResource, DbtProject, dbt_assets

from .. import build, ioc, profile
from ..client import PROJECT_ROOT

TRANSFORM_DIR = PROJECT_ROOT / "transform"
REFERENCE_SCRIPT = PROJECT_ROOT / "powerbi" / "reference" / "run_expected.py"
POWERBI_REFERENCE = PROJECT_ROOT / "powerbi" / "expected_values.md"    # what the .pbix visuals were checked against
RECONCILIATION_TOLERANCE = 0.10                                         # D26 decision 5, fixed before computing
MARTS = ["fact_trade_world", "fact_trade_bilateral", "dim_country", "dim_commodity", "dim_flow"]


class PipelinePaths(dg.ConfigurableResource):
    """Where the data lives. data_root holds data/raw/ (read only) and receives data/warehouse.duckdb, data/marts/
    and data/reports/."""

    data_root: str = str(PROJECT_ROOT)

    @property
    def root(self) -> Path:
        return Path(self.data_root).resolve()

    @property
    def raw(self) -> Path:
        return self.root / "data" / "raw"

    @property
    def marts(self) -> Path:
        return self.root / "data" / "marts"

    @property
    def reports(self) -> Path:
        return self.root / "data" / "reports"

    @property
    def warehouse(self) -> Path:
        return self.root / "data" / "warehouse.duckdb"

    def dbt_args(self) -> list[str]:
        """--vars with absolute paths: dagster-dbt starts dbt inside transform/, so the relative defaults would break."""
        return ["--vars", json.dumps({"raw_root": self.raw.as_posix(), "marts_root": self.marts.as_posix()})]

    def dbt_env(self) -> None:
        """profiles.yml reads the warehouse path from OLIVEOIL_WAREHOUSE (default: relative, for build.py)."""
        os.environ["OLIVEOIL_WAREHOUSE"] = self.warehouse.as_posix()


def captured(fn, *args):
    """Run fn and return (result, printed text): the CLI modules report by printing."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = fn(*args)
    return result, out.getvalue()


def code_block(text: str) -> dg.MetadataValue:
    return dg.MetadataValue.md(f"```\n{text.strip()}\n```")


# ---------------------------------------------------------------------------------------------------------------------
# External assets: produced outside Dagster, shown for lineage
# ---------------------------------------------------------------------------------------------------------------------

RAW_COMTRADE = dg.AssetSpec(
    ["raw", "comtrade"], group_name="raw", kinds={"json"},
    description="UN Comtrade responses, one immutable run=<UTC timestamp> folder per pull, with a manifest (D4, D5). "
                "Landed by `uv run python -m oliveoil.pull <plan>`, never by Dagster.",
)
RAW_IOC = dg.AssetSpec(
    ["raw", "ioc"], group_name="raw", kinds={"pdf", "excel"},
    description="IOC balance files (HO-W.xls and four 'key figures' PDFs) downloaded by hand into data/raw/ioc/run=*/ (D25, D26).",
)
RAW_REFERENCE = dg.AssetSpec(
    ["raw", "reference"], group_name="raw", kinds={"json"},
    description="Comtrade Reporters.json, the country reference list (pulled once).",
)
POWERBI_REPORT = dg.AssetSpec(
    ["powerbi", "olive_oil_trade"], group_name="serving", kinds={"powerbi"},
    deps=[*MARTS, "ioc_balance_versions"],
    description="powerbi/olive oil trade dashboard.pbix: imports the Parquet marts through the DataFolder parameter. "
                "Refreshed by hand in Power BI Desktop (Home > Refresh); Power Query and DAX do the work left to "
                "them by D17.",
)


# ---------------------------------------------------------------------------------------------------------------------
# Python assets
# ---------------------------------------------------------------------------------------------------------------------

@dg.asset(deps=[RAW_COMTRADE.key], group_name="guards", kinds={"python"})
def comtrade_raw_gate(context: dg.AssetExecutionContext, paths: PipelinePaths) -> dg.MaterializeResult:
    """The build guards of oliveoil.build (D18): every ok manifest line has its file with the right hash and row count,
    and every planned classic request has a good file. Fails, and so stops dbt, otherwise."""
    verified, log = captured(profile.verification, paths.root, "built")
    complete = False
    if verified:
        complete, more = captured(build.completeness, paths.root)
        log += more
    context.log.info(log)
    if not (verified and complete):
        raise dg.Failure(description="raw Comtrade layer failed the build guards; dbt was not run",
                         metadata={"guard output": code_block(log)})
    runs = sorted(p.name for p in (paths.raw / "comtrade").glob("run=*") if p.is_dir())
    return dg.MaterializeResult(metadata={
        "runs": len(runs),
        "latest_run": runs[-1],
        "manifest_lines": len(build.manifests(paths.root)),
        "planned_requests": len(build.planned_slices()),
        "guard output": code_block(log),
    })


@dg.asset(deps=[RAW_IOC.key], group_name="ioc", kinds={"python", "parquet"})
def ioc_balance_versions(context: dg.AssetExecutionContext, paths: PipelinePaths) -> dg.MaterializeResult:
    """Every published version of the IOC balances, one long table (D26). Version choice is Power Query's job."""
    try:
        run_dir = ioc.latest_run(paths.raw / "ioc")
        rows, log = captured(ioc.build, run_dir)
    except ioc.IocError as error:
        raise dg.Failure(description=f"IOC extraction failed: {error}") from error
    out = paths.marts / "ioc_balance_versions.parquet"
    ioc.write_parquet(rows, out)
    context.log.info(log)
    crop_years = sorted({r["crop_year"] for r in rows})
    return dg.MaterializeResult(metadata={
        "rows": len(rows),
        "raw_run": run_dir.name,
        "source_files": len({r["source_file"] for r in rows}),
        "crop_years": f"{crop_years[0]} to {crop_years[-1]}",
        "path": dg.MetadataValue.path(str(out)),
        "parser output": code_block(log),
    })


# ---------------------------------------------------------------------------------------------------------------------
# dbt
# ---------------------------------------------------------------------------------------------------------------------

dbt_project = DbtProject(project_dir=TRANSFORM_DIR, profiles_dir=TRANSFORM_DIR)


def dbt_manifest_is_stale() -> bool:
    """True when target/manifest.json is missing or older than a dbt source file. Dagster loads this module in every
    step process, so `dbt parse` (about 15 s) runs only when something changed, not on each load."""
    manifest = dbt_project.manifest_path
    if not manifest.exists():
        return True
    sources = [p for p in TRANSFORM_DIR.rglob("*") if p.suffix in (".sql", ".yml", ".csv")
               and not {"target", "logs", "dbt_packages"} & set(p.relative_to(TRANSFORM_DIR).parts)]
    return max(p.stat().st_mtime for p in sources) > manifest.stat().st_mtime


if dbt_manifest_is_stale():
    dbt_project.preparer.prepare(dbt_project)

ROOT_MODEL_DEPS = {                      # dbt models that read data/raw/ directly (no ref): their upstream in Dagster
    "stg_comtrade_manifest": [comtrade_raw_gate.key],
    "stg_reference_reporters": [comtrade_raw_gate.key, RAW_REFERENCE.key],
    "dim_flow": [],                      # constant values written in the SQL
}


class OliveOilDbtTranslator(DagsterDbtTranslator):
    """Groups dbt assets by layer and wires the models that read raw files to the gate (and so to data/raw/)."""

    def get_asset_spec(self, manifest: Mapping[str, Any], unique_id: str, project: DbtProject | None) -> dg.AssetSpec:
        spec = super().get_asset_spec(manifest, unique_id, project)
        props = manifest["nodes"].get(unique_id)
        if props is None:                 # a source: its key comes from meta.dagster.asset_key (ioc_balance_versions)
            return spec
        if props["resource_type"] == "seed":
            return spec.replace_attributes(group_name="dbt_seeds")
        if props["resource_type"] != "model":
            return spec
        spec = spec.replace_attributes(group_name=f"dbt_{props['fqn'][1]}")
        upstream = [n for n in props["depends_on"]["nodes"] if n.split(".")[0] in ("model", "seed")]
        if not upstream:
            if props["name"] not in ROOT_MODEL_DEPS:
                raise ValueError(f"dbt model {props['name']} reads no other model: add it to ROOT_MODEL_DEPS")
            if ROOT_MODEL_DEPS[props["name"]]:
                spec = spec.merge_attributes(deps=ROOT_MODEL_DEPS[props["name"]])
        return spec


@dbt_assets(
    manifest=dbt_project.manifest_path,
    project=dbt_project,
    dagster_dbt_translator=OliveOilDbtTranslator(
        settings=DagsterDbtTranslatorSettings(enable_asset_checks=True, enable_source_tests_as_checks=True)
    ),
)
def olive_oil_dbt(context: dg.AssetExecutionContext, dbt: DbtCliResource, paths: PipelinePaths):
    """`dbt build`: seeds, models and their tests in DAG order (warn-severity tests report, error ones stop)."""
    paths.marts.mkdir(parents=True, exist_ok=True)         # the dbt-duckdb external materialization does not create it
    paths.dbt_env()
    yield from dbt.cli(["build", *paths.dbt_args()], context=context).stream()


@dg.asset(deps=MARTS, group_name="docs", kinds={"dbt", "html"})
def dbt_docs_site(context: dg.AssetExecutionContext, dbt: DbtCliResource, paths: PipelinePaths) -> dg.MaterializeResult:
    """dbt docs as one self-contained HTML file (lineage graph, model and column descriptions, tests)."""
    paths.dbt_env()
    target = paths.reports / "dbt_docs"
    dbt.cli(["docs", "generate", "--static", *paths.dbt_args()], target_path=target).wait()
    page = target / "static_index.html"
    if not page.is_file():
        raise dg.Failure(description=f"dbt docs generate did not write {page}")
    return dg.MaterializeResult(metadata={"open in a browser": dg.MetadataValue.path(str(page)),
                                          "size_kb": round(page.stat().st_size / 1024)})


# ---------------------------------------------------------------------------------------------------------------------
# Expected values and the reconciliation
# ---------------------------------------------------------------------------------------------------------------------

def load_reference_module():
    spec = importlib.util.spec_from_file_location("run_expected", REFERENCE_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sections(markdown: str) -> dict[str, str]:
    """'## title' -> text of that section, to name what changed."""
    parts = markdown.split("\n## ")
    return {part.split("\n", 1)[0]: part for part in parts[1:]}


@dg.asset(
    deps=[*MARTS, "ioc_balance_versions"],
    group_name="checks",
    kinds={"duckdb", "markdown"},
    check_specs=[
        dg.AssetCheckSpec(
            "d26_reconciliation_within_tolerance", asset="powerbi_expected_values", blocking=True,
            description="D26: Comtrade 2023 HS 1509 exports without intra-EU trade (implied volume) against 3/4 of IOC "
                        "2022/23 + 1/4 of 2023/24 world exports. Tolerance +/-10%, fixed before the first computation.",
        ),
        dg.AssetCheckSpec(
            "matches_powerbi_reference", asset="powerbi_expected_values",
            description="The regenerated expected values equal powerbi/expected_values.md, the numbers every .pbix visual "
                        "was checked against. A difference means a rebuild moved a number shown in the report.",
        ),
    ],
)
def powerbi_expected_values(context: dg.AssetExecutionContext, paths: PipelinePaths):
    """powerbi/reference/expected.sql over the marts (SQL only, independent of the DAX), written to data/reports/."""
    reference = load_reference_module()
    blocks = reference.run_blocks(paths.marts)
    text = reference.render(blocks)
    paths.reports.mkdir(parents=True, exist_ok=True)
    out = paths.reports / "expected_values.md"
    out.write_text(text, encoding="utf-8")

    name, _, cols, rows = next(b for b in blocks if b[0] == "p3_reconciliation")
    rec = dict(zip(cols, rows[0]))
    difference = rec["difference_pct"]
    within = abs(difference) <= RECONCILIATION_TOLERANCE
    if within != rec["result"].startswith("PASS"):
        raise dg.Failure(description=f"tolerance here ({RECONCILIATION_TOLERANCE}) and in expected.sql disagree: {rec['result']}")
    comtrade_kt = rec["comtrade_implied_volume_kg"] / 1e6
    ioc_kt = rec["ioc_calendar_2023_kt"]

    committed = POWERBI_REFERENCE.read_text(encoding="utf-8")
    new, old = sections(text), sections(committed)
    changed = sorted(t for t in new.keys() | old.keys() if new.get(t) != old.get(t))
    same = text == committed

    yield dg.MaterializeResult(
        metadata={
            "path": dg.MetadataValue.path(str(out)),
            "tables": len(blocks),
            "reconciliation_difference_pct": round(100 * difference, 2),
            "comtrade_2023_kt": round(comtrade_kt, 1),
            "ioc_calendar_2023_kt": round(ioc_kt, 1),
        },
        check_results=[
            dg.AssetCheckResult(
                check_name="d26_reconciliation_within_tolerance", passed=within,
                metadata={"difference_pct": round(100 * difference, 2), "tolerance_pct": 100 * RECONCILIATION_TOLERANCE,
                          "comtrade_2023_kt": round(comtrade_kt, 1), "ioc_calendar_2023_kt": round(ioc_kt, 1)},
            ),
            dg.AssetCheckResult(
                check_name="matches_powerbi_reference", passed=same, severity=dg.AssetCheckSeverity.WARN,
                metadata={"changed_sections": dg.MetadataValue.json(changed), "reference": str(POWERBI_REFERENCE)},
            ),
        ],
    )


# ---------------------------------------------------------------------------------------------------------------------
# Job, sensor, definitions
# ---------------------------------------------------------------------------------------------------------------------

build_pipeline = dg.define_asset_job(
    "build_pipeline",
    selection=dg.AssetSelection.all(),
    description="Everything from the raw layer to the expected values and the dbt docs (no API call).",
)


def raw_run_folders(paths: PipelinePaths) -> list[str]:
    """'comtrade/run=...', 'ioc/run=...': one entry per landed raw run."""
    return sorted(f"{p.parent.name}/{p.name}" for p in paths.raw.glob("*/run=*") if p.is_dir())


@dg.sensor(job=build_pipeline, minimum_interval_seconds=300, default_status=dg.DefaultSensorStatus.STOPPED)
def new_raw_run_sensor(context: dg.SensorEvaluationContext, paths: PipelinePaths) -> dg.SensorResult:
    """Rebuild when a new raw run folder lands (a Comtrade re-pull catches revisions, D4). Off by default: turn it on
    in the UI. The first evaluation only records the folders already there."""
    current = raw_run_folders(paths)
    cursor = json.dumps(current)
    if context.cursor is None:
        return dg.SensorResult(skip_reason=f"first evaluation: recorded {len(current)} raw run folders", cursor=cursor)
    new = sorted(set(current) - set(json.loads(context.cursor)))
    if not new:
        return dg.SensorResult(skip_reason="no new raw run folder", cursor=cursor)
    return dg.SensorResult(
        run_requests=[dg.RunRequest(run_key="|".join(new), tags={"new_raw_runs": ", ".join(new)})],
        cursor=cursor,
    )


def make_definitions(data_root: Path | str = PROJECT_ROOT) -> dg.Definitions:
    return dg.Definitions(
        assets=[RAW_COMTRADE, RAW_IOC, RAW_REFERENCE, comtrade_raw_gate, ioc_balance_versions, olive_oil_dbt,
                powerbi_expected_values, dbt_docs_site, POWERBI_REPORT],
        jobs=[build_pipeline],
        sensors=[new_raw_run_sensor],
        resources={"dbt": DbtCliResource(project_dir=dbt_project), "paths": PipelinePaths(data_root=str(data_root))},
    )


defs = make_definitions()
