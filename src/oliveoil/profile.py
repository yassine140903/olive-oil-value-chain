"""Run the D9 gate queries in sql/profile/ over the raw files with DuckDB and print every result.

    uv run python -m oliveoil.profile [data_root]

Order: verify the manifests (every ok file exists and its hash matches, D5.7; any problem stops the run), 00_setup.sql,
the guards in sql/profile/guards/ (each must return zero rows, otherwise stop), then the other .sql files.
Reads data/raw/comtrade/ only; writes nothing (the DuckDB database lives in memory).
`data_root` (optional) points at another folder that holds data/raw/comtrade/, for offline tests. Default: the project.
"""

from __future__ import annotations

import gzip
import os
import sys
from pathlib import Path

import duckdb

from . import landing
from .client import PROJECT_ROOT

SQL_DIR = PROJECT_ROOT / "sql" / "profile"
GUARD_DIR = SQL_DIR / "guards"


def print_table(columns: list[str], rows: list[tuple], limit: int = 400) -> None:
    print(" | ".join(columns))
    for row in rows[:limit]:
        print(" | ".join("" if v is None else str(v) for v in row))
    print(f"({len(rows)} rows{', first %d shown' % limit if len(rows) > limit else ''})\n")


def run_file(con, sql_file: Path) -> list[tuple[list[str], list[tuple]]]:
    """Run every statement of a .sql file. Returns (columns, rows) for each SELECT, in order."""
    tables = []
    for statement in con.extract_statements(sql_file.read_text(encoding="utf-8")):
        cursor = con.execute(statement.query)
        if statement.type == duckdb.StatementType.SELECT:
            tables.append(([col[0] for col in cursor.description], cursor.fetchall()))
    return tables


def largest_response_mb(run_dir: Path) -> str:
    """Review fix 5: the biggest response file of a run, uncompressed. Informs a later bilateral read (32 MB limit)."""
    sizes = [(len(gzip.decompress(path.read_bytes())), path) for path in run_dir.rglob("response.json.gz")]
    if not sizes:
        return "no response files"
    size, path = max(sizes)
    return f"largest response file {size / 1_000_000:.2f} MB uncompressed ({path.relative_to(run_dir).as_posix()})"


def verification(data_root: Path, what: str = "profiled") -> bool:
    """Verify every run's manifest (D5.7, review fix 6) and print one line per run. False = stop: nothing may be read.
    Shared with checks.py; `what` only changes the wording of the failure message."""
    runs = sorted((data_root / "data" / "raw" / "comtrade").glob("run=*/_manifest.jsonl"))
    if not runs:
        print("no landed runs under data/raw/comtrade/")
        return False

    all_problems = []
    for manifest in runs:
        problems = landing.verify_manifest(manifest.parent)
        print(f"{manifest.parent.name}: {'manifest ok' if not problems else 'MANIFEST PROBLEMS'}; "
              f"{largest_response_mb(manifest.parent)}")
        all_problems += [f"{manifest.parent.name}: {problem}" for problem in problems]
    if all_problems:                            # review fix 6: no SQL on files we cannot trust
        print(f"\nVERIFICATION FAILED, nothing was {what}:")
        for problem in all_problems:
            print(f"  {problem}")
        return False
    return True


def print_empty_overrides(con) -> None:
    """Review fix 2: say it loudly when an empty re-pull was skipped in favour of an older non-empty file."""
    overrides = con.execute("select request_key, skipped_empty_run, chosen_run from empty_overrides").fetchall()
    if overrides:
        print("\n" + "!" * 78)
        print(f"WARNING: {len(overrides)} request(s) have a newest file with 0 rows; an older non-empty file is used instead")
        print_table(["request_key", "skipped_empty_run", "chosen_run"], overrides)
        print("!" * 78)


def main(data_root: Path = PROJECT_ROOT) -> int:
    os.chdir(data_root)                         # the SQL files use paths relative to the root that holds data/
    if not verification(data_root):
        return 1

    con = duckdb.connect()
    setup_tables = run_file(con, SQL_DIR / "00_setup.sql")

    print_empty_overrides(con)

    print("\n=== 00_setup.sql ===")
    for columns, rows in setup_tables:
        print_table(columns, rows)

    for guard in sorted(GUARD_DIR.glob("*.sql")):      # review fix 1: a guard must return no rows
        for columns, rows in run_file(con, guard):
            if rows:
                print(f"\nGUARD FAILED: {guard.name}, nothing else was run. Offending rows:")
                print_table(columns, rows)
                return 1
        print(f"guard ok: {guard.name}")

    for sql_file in sorted(SQL_DIR.glob("*.sql")):
        if sql_file.name == "00_setup.sql":
            continue
        print(f"\n=== {sql_file.name} ===")
        for columns, rows in run_file(con, sql_file):
            print_table(columns, rows)
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else PROJECT_ROOT))
