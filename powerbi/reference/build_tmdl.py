"""Generate powerbi/page3_model.tmdl: ONE TMDL script for the page 3 (M5) model additions, from the .pq and .dax files.

Run from the repo root:
    uv run python powerbi/reference/build_tmdl.py            # writes powerbi/page3_model.tmdl
    uv run python powerbi/reference/build_tmdl.py --check    # only re-generate in memory and compare with the file on disk

Nothing is retyped: M comes from powerbi/queries/*.pq (body from the `let` line on, the header comment becomes the description),
DAX from section 10 of powerbi/measures.dax (the comment lines right above a measure become its description).

How the script behaves in Power BI Desktop (TMDL view > paste > Apply; see docs, "TMDL scripts": createOrReplace "creates or
replaces the specified semantic model objects and all the descendants", and its example `ref table Sales` + one measure replaces
only that measure and leaves the rest of the table alone):
  * `expression ...`            two NEW shared expressions (queries with "Enable load" off): stg_ioc_balance_versions, ioc_country_map
  * `table fact_balance`, `table dim_crop_year`   two NEW tables, M partitions, typed columns, summarizeBy none
  * `relationship ...`          two NEW relationships, many to one, single direction
  * `ref table _Measures` + measures   ONLY ADDS the section 10 measures to the existing _Measures table. `ref table` names the table
                                without redefining it, so no existing table, column or measure is replaced or deleted.
Use: Desktop 2.159 > TMDL view > new tab > paste the whole file > Apply, then Home > Refresh (the new tables have no data before).
Apply it once on a model that does not have these objects yet. Applying it again replaces only the objects named here
(the names and GUIDs are fixed).
"""

from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
QUERIES = REPO / "powerbi" / "queries"
DAX_FILE = REPO / "powerbi" / "measures.dax"
OUT_FILE = REPO / "powerbi" / "page3_model.tmdl"
NS = uuid.UUID("6f1c0c1e-5a43-4b0e-9a7e-0d5e3d3a5e11")      # fixed namespace: lineage tags and relationship names are stable
T = "\t"
FOLDER = "10 Page 3"

# measure name -> formatString (None = text or no format). Every section 10 measure must be listed (checked).
M_USD = '$#,0.0,,"M"'
FORMATS: dict[str, str | None] = {
    "Production kt": "#,0.0", "Imports kt": "#,0.0", "Exports kt": "#,0.0", "Consumption kt": "#,0.0",
    "Balance status": None,
    "Balance font colour (grey if estimate)": None,
    "Tunisia production kt": "#,0", "Tunisia harvest mean": "#,0.0", "Tunisia harvest SD": "#,0.0", "Tunisia harvest CV": "0.00",
    "Tunisia harvests counted": "0", "Tunisia harvest change %": "0.0%",
    "Gauge crop year start": "0", "Gauge crop year label": None, "Tunisia gauge value": "#,0", "Tunisia gauge target": "#,0.0",
    "Tunisia gauge vs target %": "0.0%", "Tunisia gauge max": "#,0",
    "Tunisia reported exports 2023 USD": M_USD, "Mirror imports from Tunisia 2023 USD": M_USD, "Mirror gap % 2023": "0.0%",
    "Tunisia export value USD": M_USD, "World export value USD": M_USD, "Tunisia share of world export value": "0.0%",
    "Tunisia export kg": "#,0", "Tunisia kilos source": None, "World export kg (implied)": "#,0",
    "Tunisia share of world export kilos": "0.0%", "Tunisia value share minus kilo share": "0.0%",
    "Reconciliation tolerance": "0%", "Reconciliation intra-EU export value 2023 USD": M_USD,
    "Reconciliation extra-EU export value 2023 USD": M_USD, "Reconciliation Comtrade 2023 kg": "#,0",
    "Reconciliation Comtrade 2023 kt": "#,0", "Reconciliation IOC 2023 kg": "#,0", "Reconciliation IOC 2023 kt": "#,0",
    "Reconciliation difference %": "0.0%", "Reconciliation result": None,
}

# Typed columns of the two new tables: (name, dataType, extra property lines). summarizeBy none everywhere (no auto-sum of kt / flags).
DIM_CROP_YEAR_COLS = [
    ("crop_year", "string", []), ("crop_year_label", "string", ["sortByColumn: sort_key"]), ("start_year", "int64", ["formatString: 0"]),
    ("start_date", "dateTime", ["formatString: Long Date"]), ("end_date", "dateTime", ["formatString: Long Date"]),
    ("sort_key", "int64", ["formatString: 0"]), ("is_estimate", "boolean", []),
]
FACT_BALANCE_COLS = [
    ("crop_year", "string", []), ("country_code", "int64", ["formatString: 0"]), ("country_ioc", "string", []),
    ("entity_type", "string", []), ("is_total", "boolean", []), ("is_eu_aggregate", "boolean", []), ("status", "string", []),
    ("source_file", "string", []), ("published_date", "dateTime", ["formatString: Long Date"]),
    ("production_kt", "double", ["formatString: #,0.0"]), ("imports_kt", "double", ["formatString: #,0.0"]),
    ("exports_kt", "double", ["formatString: #,0.0"]), ("consumption_kt", "double", ["formatString: #,0.0"]),
    ("production_kg", "double", ["formatString: #,0"]), ("imports_kg", "double", ["formatString: #,0"]),
    ("exports_kg", "double", ["formatString: #,0"]), ("consumption_kg", "double", ["formatString: #,0"]),
]


def guid(name: str) -> str:
    return str(uuid.uuid5(NS, name))


def q(name: str) -> str:
    """TMDL object name, single-quoted when it has a dot, equals, colon, quote or whitespace (quotes doubled)."""
    if re.search(r"[.=:'\s]", name):
        return "'" + name.replace("'", "''") + "'"
    return name


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def describe(lines: list[str], depth: int) -> list[str]:
    return [f"{T * depth}/// {ln}".rstrip() for ln in lines if ln.strip()]


def split_pq(name: str) -> tuple[list[str], list[str]]:
    """(header comment lines, M body from the `let` line on). The body is the file text unchanged."""
    lines = read(QUERIES / f"{name}.pq").rstrip("\n").split("\n")
    start = next(i for i, ln in enumerate(lines) if ln.strip() == "let")
    header = [ln[2:].strip() for ln in lines[:start] if ln.startswith("//")]
    return header, lines[start:]


def body(lines: list[str], depth: int) -> list[str]:
    return [(T * depth + ln) if ln.strip() else "" for ln in lines]


def expression(name: str) -> list[str]:
    header, m = split_pq(name)
    return [
        *describe(header, 1),
        f"{T}expression {q(name)} =",
        *body(m, 3),
        f"{T * 2}lineageTag: {guid('expression ' + name)}",
        f"{T * 2}annotation PBI_ResultType = Table",
        "",
    ]


def table(name: str, cols: list[tuple[str, str, list[str]]]) -> list[str]:
    header, m = split_pq(name)
    out = [*describe(header, 1), f"{T}table {q(name)}", f"{T * 2}lineageTag: {guid('table ' + name)}", ""]
    for col, dtype, extra in cols:
        out += [f"{T * 2}column {q(col)}", f"{T * 3}dataType: {dtype}", *[f"{T * 3}{e}" for e in extra],
                f"{T * 3}lineageTag: {guid(f'column {name}.{col}')}", f"{T * 3}summarizeBy: none", f"{T * 3}sourceColumn: {col}", ""]
    out += [f"{T * 2}partition {q(name)} = m", f"{T * 3}mode: import", f"{T * 3}source =", *body(m, 4), "",
            f"{T * 2}annotation PBI_ResultType = Table", ""]
    return out


def section10_measures() -> list[dict]:
    text = read(DAX_FILE)
    sec = text[text.index("// 10. PAGE 3"):].split("\n")
    measures, comments, i = [], [], 0
    while i < len(sec):
        ln = sec[i]
        if ln.startswith("//"):
            comments.append(ln[2:].strip())
            i += 1
        elif not ln.strip():
            comments, i = [], i + 1
        else:
            m = re.match(r"^(\S.*?) =\s*$", ln)
            if not m:
                raise SystemExit(f"measures.dax: cannot read measure header at section line {i}: {ln!r}")
            j = i + 1
            while j < len(sec) and sec[j].strip():
                j += 1
            measures.append({"name": m.group(1), "doc": [c for c in comments if c], "expr": sec[i + 1:j]})
            comments, i = [], j
    return measures


def measures_block() -> list[str]:
    out = [f"{T}ref table _Measures", ""]
    measures = section10_measures()
    names = {m["name"] for m in measures}
    if names != set(FORMATS):
        raise SystemExit(f"build_tmdl: FORMATS and section 10 differ: only in DAX {sorted(names - set(FORMATS))}, only in FORMATS {sorted(set(FORMATS) - names)}")
    for m in measures:
        out += describe(m["doc"], 2)
        out += [f"{T * 2}measure {q(m['name'])} =", *body(m["expr"], 4)]
        fmt = FORMATS[m["name"]]
        if fmt is not None:
            out.append(f"{T * 3}formatString: " + ('"' + fmt.replace('"', '""') + '"' if '"' in fmt else fmt))
        out += [f"{T * 3}displayFolder: {FOLDER}", ""]
    return out


def relationships() -> list[str]:
    out = []
    for frm, to in [("fact_balance.country_code", "dim_country.code"), ("fact_balance.crop_year", "dim_crop_year.crop_year")]:
        out += [f"{T}relationship {guid('relationship ' + frm + ' ' + to)}", f"{T * 2}fromColumn: {frm}", f"{T * 2}toColumn: {to}",
                f"{T * 2}fromCardinality: many", f"{T * 2}toCardinality: one", f"{T * 2}crossFilteringBehavior: oneDirection", ""]
    return out


def build() -> str:
    # No comment lines in the script: TMDL has only /// descriptions, and the command must be the first line.
    head = ["createOrReplace", ""]
    lines = [*head, *expression("stg_ioc_balance_versions"), *expression("ioc_country_map"),
             *table("dim_crop_year", DIM_CROP_YEAR_COLS), *table("fact_balance", FACT_BALANCE_COLS),
             *relationships(), *measures_block()]
    return "\n".join(lines).rstrip("\n") + "\n"


def main(argv: list[str]) -> int:
    text = build()
    if "--check" in argv:
        disk = OUT_FILE.read_text(encoding="utf-8").replace("\r\n", "\n") if OUT_FILE.exists() else None
        print("page3_model.tmdl is up to date" if disk == text else "page3_model.tmdl is OUT OF DATE (run build_tmdl.py)")
        return 0 if disk == text else 1
    OUT_FILE.write_text(text, encoding="utf-8", newline="\n")
    print(f"written: {OUT_FILE} ({len(text.splitlines())} lines, {len(section10_measures())} measures)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
