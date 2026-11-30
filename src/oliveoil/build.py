"""Build the star schema: guards first, then dbt.

    uv run python -m oliveoil.build [--data-root PATH] [extra dbt build args]

Steps, in order; any failure stops the run before dbt reads a single file:
  1. verify every run's manifest (every ok file exists, data hash and row count match: profile.verification,
     landing.verify_manifest). dbt itself does not check any of that.
  2. completeness: every classic request of the world and bilateral plans (plans.py) has an ok file with data in some
     manifest. A failed or never-pulled slice would otherwise become a full-value "not split by grade" remainder line.
  3. create data/marts/ (the dbt-duckdb `external` materialization does not).
  4. IOC balances (M6, D29): `oliveoil.ioc` on the newest data/raw/ioc/run=* folder writes
     data/marts/ioc_balance_versions.parquet, which dbt now tests as a source. Its own guards stop the run on failure.
  5. `dbt build --project-dir transform --profiles-dir transform <extra args>`, exit code of dbt.

The Dagster definitions (oliveoil.orchestrate, M6) run the same steps as an asset graph; this module stays the plain
command-line entry point.

Extra arguments go to `dbt build` as they are (`--select ...`, `--vars ...`, `--full-refresh`). `--data-root PATH`
(consumed here, optional) points at another folder that holds data/raw/ and receives data/warehouse.duckdb and
data/marts/, for offline tests. Default: the project root. Network: none. Reads data/raw/, never writes there.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import ioc, landing, plans, profile
from .client import PROJECT_ROOT
from .pull import ENDPOINT

TRANSFORM_DIR = PROJECT_ROOT / "transform"


def manifests(data_root: Path) -> list[dict]:
    """Every manifest line of every run under data_root/data/raw/comtrade/."""
    lines = []
    for manifest in sorted((data_root / "data" / "raw" / "comtrade").glob("run=*/_manifest.jsonl")):
        lines += landing.read_manifest(manifest.parent)
    return lines


def planned_slices() -> list[tuple[str, dict]]:
    """(label, request params) of every classic call of the world and bilateral plans (D1, D2). Audit is out of scope."""
    return [
        (f"{job.level}/{job.hs}/flow={job.flow}/period={landing.period_label(list(job.periods))}", job.params())
        for plan in (plans.world_plan(), plans.bilateral_plan())
        for job in plan
        if job.mode == "classic"
    ]


def missing_slices(lines: list[dict]) -> list[str]:
    """Planned classic requests with no ok manifest line that has a file. A call that hit the record cap is split by
    reporter (D2): its own line has no file but its halves do, so it counts as covered when an ok file exists for
    the same request plus reporterCode (a failed half has its own key and is caught by the dbt completeness test)."""
    ok_keys = {line["request_key"] for line in lines if line["ok"] and line["file"]}
    split_parts = [line["request"] for line in lines if line["ok"] and line["file"] and "reporterCode" in line["request"]]
    missing = []
    for label, params in planned_slices():
        if landing.request_key(ENDPOINT, params) in ok_keys:
            continue
        if any({k: v for k, v in part.items() if k != "reporterCode"} == params for part in split_parts):
            continue
        missing.append(label)
    return missing


def completeness(data_root: Path) -> bool:
    missing = missing_slices(manifests(data_root))
    n = len(planned_slices())
    if missing:
        print(f"\nCOMPLETENESS FAILED: {len(missing)} of {n} planned classic requests have no good file, dbt was not run:")
        for label in missing:
            print(f"  {label}")
        print("Pull them again (python -m oliveoil.pull <plan>) before building.")
        return False
    print(f"completeness ok: all {n} planned classic requests (world and bilateral) have a good file")
    return True


def extract_ioc(data_root: Path) -> bool:
    """Step 4: rebuild the IOC version table from the newest raw IOC run (offline, guarded by oliveoil.ioc)."""
    try:
        run_dir = ioc.latest_run(data_root / "data" / "raw" / "ioc")
        rows = ioc.build(run_dir)
    except ioc.IocError as error:
        print(f"\nIOC EXTRACTION FAILED, dbt was not run: {error}")
        return False
    out = data_root / "data" / "marts" / "ioc_balance_versions.parquet"
    ioc.write_parquet(rows, out)
    print(f"ioc ok: {len(rows)} rows from {run_dir.name} written to {out.name}")
    return True


def run_dbt(extra_args: list[str]) -> int:
    from dbt.cli.main import dbtRunner       # imported late: guards above must not need dbt

    result = dbtRunner().invoke(
        ["build", "--project-dir", str(TRANSFORM_DIR), "--profiles-dir", str(TRANSFORM_DIR), *extra_args]
    )
    if result.exception is not None:
        print(f"dbt failed to run: {result.exception}")
        return 2
    return 0 if result.success else 1


def main(argv: list[str], data_root: Path = PROJECT_ROOT) -> int:
    if argv and argv[0] == "--data-root":
        if len(argv) < 2:
            print("--data-root needs a path")
            return 2
        data_root, argv = Path(argv[1]).resolve(), argv[2:]
    os.chdir(data_root)                         # dbt paths (data/raw, data/marts, data/warehouse.duckdb) are relative

    if not profile.verification(data_root, what="built"):
        return 1
    if not completeness(data_root):
        return 1
    Path("data/marts").mkdir(parents=True, exist_ok=True)
    if not extract_ioc(data_root):
        return 1
    return run_dbt(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
