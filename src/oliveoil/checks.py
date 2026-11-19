"""Informational checks in sql/checks/ over the raw files (nothing stops here, unlike the guards of profile.py).

    uv run python -m oliveoil.checks [audit|mirror|all] [data_root]

    audit   D6: the plus (full breakdown) audit files against the classic files. Skipped with a message until the
            audit has been pulled (`uv run python -m oliveoil.pull audit`).
    mirror  D3/D9/D12: importers' reports of HS 1509 imports from Tunisia 2023 (classic bilateral files).

Order: verify the manifests (any problem stops the run, like profile.py), sql/profile/00_setup.sql (its views are reused,
not copied), sql/checks/00_views_*.sql (bilateral classic rows, country names), then the chosen sql/checks/<name>_*.sql files in name order.
Reads data/raw/comtrade/ only; writes nothing (the DuckDB database lives in memory).
`data_root` (optional) points at another folder that holds data/raw/comtrade/, for offline tests. Default: the project.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import duckdb

from . import profile
from .client import PROJECT_ROOT

SQL_DIR = PROJECT_ROOT / "sql" / "checks"
CHECKS = ("audit", "mirror")

# Files that must exist before the SQL can be run: read_json fails on a glob that matches nothing.
CLASSIC_WORLD = ("mode=classic/level=world", "classic world files (uv run python -m oliveoil.pull world)")
CLASSIC_BILATERAL = ("mode=classic/level=bilateral", "classic bilateral files (uv run python -m oliveoil.pull bilateral)")
PLUS = "mode=plus"


def landed_files(data_root: Path, folder: str) -> list[Path]:
    """Response files under data/raw/comtrade/run=*/<folder>/. Same layout as landing.py."""
    return list((data_root / "data" / "raw" / "comtrade").glob(f"run=*/{folder}/**/response.json.gz"))


def count_rows(con, view: str) -> int:
    return con.execute(f"select count(*) from {view}").fetchone()[0]


def run_check(con, name: str) -> None:
    """Run every sql/checks/<name>_*.sql file and print every result. The *_00_views.sql file only defines views."""
    for sql_file in sorted(SQL_DIR.glob(f"{name}_*.sql")):
        tables = profile.run_file(con, sql_file)
        if tables:
            print(f"\n=== {sql_file.name} ===")
        for columns, rows in tables:
            profile.print_table(columns, rows)


def main(which: str = "all", data_root: Path = PROJECT_ROOT) -> int:
    os.chdir(data_root)                         # the SQL files use paths relative to the root that holds data/
    chosen = CHECKS if which == "all" else (which,)

    if not profile.verification(data_root, what="checked"):
        return 1

    missing = [text for folder, text in (CLASSIC_WORLD, CLASSIC_BILATERAL) if not landed_files(data_root, folder)]
    if missing:                                 # the audit and the mirror both read classic world and bilateral files
        print("\nnothing was checked, these files are not landed yet: " + "; ".join(missing))
        return 1

    con = duckdb.connect()
    profile.run_file(con, profile.SQL_DIR / "00_setup.sql")          # manifest, ok_files, raw_rows (classic world) ...
    profile.print_empty_overrides(con)
    profile.run_file(con, SQL_DIR / "00_views_bilateral.sql")        # ... and classic_bilateral_rows
    if (data_root / "data" / "raw" / "reference" / "Reporters.json").exists():
        profile.run_file(con, SQL_DIR / "00_views_reporters.sql")     # country names (the API sends none)
    else:
        con.execute("create view reporter_names as select 0::bigint as reporterCode, ''::varchar as name where false")

    for name in chosen:
        print(f"\n########## check: {name} ##########")
        if name == "audit" and not landed_files(data_root, PLUS):
            print("no audit files landed yet (no mode=plus response file under data/raw/comtrade/). "
                  "Pull them with: uv run python -m oliveoil.pull audit. The audit check was skipped.")
            continue
        run_check(con, name)
        view = {"audit": "plus_rows", "mirror": "mirror_rows"}[name]
        if count_rows(con, view) == 0:          # views exist after run_check; the files may all be failed or empty
            print(f"no rows in {view}: the files are landed but contain nothing to check "
                  f"(not ok in the manifest, or no matching rows).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    which = args[0] if args else "all"
    if which not in (*CHECKS, "all"):
        sys.exit("usage: uv run python -m oliveoil.checks [audit|mirror|all] [data_root]")
    sys.exit(main(which, Path(args[1]).resolve() if len(args) > 1 else PROJECT_ROOT))
