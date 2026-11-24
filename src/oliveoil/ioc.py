"""Extract the IOC olive oil balances (HO-W.xls and the four "key figures" PDFs) into one long table of every version (D26).

    uv run python -m oliveoil.ioc [--run PATH] [--out PATH]

Reads data/raw/ioc/run=*/ (the newest run folder, or --run), writes data/marts/ioc_balance_versions.parquet.
Network: none. Nothing is written to data/raw/.

One row per source file x crop year x name as printed x indicator (P production, I imports, E exports, C consumption),
value in thousand tonnes (kt). ALL versions are kept: choosing the newest one is Power Query's job (D17, D26 decision 3).
Columns: source_file, published_date, source_priority, status, crop_year ('YYYY/YY'), country_ioc, indicator, value_kt.
Crop years 2012/13 onwards. A blank cell in HO-W is "not reported" and gives NO row (blank is not zero); 0.0 is a row.

Sources and what is taken from each:
  * HO-W.xls, sheets Prod. / Imp. / Exp. / Con.: year labels on row 11 (some are shortened, '1998/9'), status of the last
    two years on row 12 ((prov.) = Provisional, (prev.) = Estimated, nothing = Final), English name in column 1.
    The Prod. sheet starts with a block of EU member rows (Cyprus ... Slovenia) that carry constant filler values; they are
    dropped, the EU row (block A) already is their total. Subtotals A and B are not countries and are dropped (they feed a guard).
    A country can sit in both block A and block B (Saudi Arabia) with a blank in one: the two rows are merged cell by cell.
  * PDFs 116, 118, 120, 122: one page, three tables each (Final, Provisional, Estimated), read with pdfplumber words grouped by
    their vertical position (pdftotext scrambles the columns). Comma and dot decimals both occur; 'a)' / 'b)' markers are dropped.
    The row "Other countries" is a residual of the PDF and is kept here as country_ioc 'Other countries'; Power Query drops it
    next to the detailed HO-W rows (it would double count). 'E.U./28' in 116 and 118 is the EU-28 of that time, stored as 'EU'.
Publication dates are the server's last-modified dates of the files (the files themselves carry none): 116 = 2022-12-15,
118 = 2023-12-13, 120 = 2024-12-16, 122 and HO-W = 2025-12-19. On a tie HO-W wins (source_priority 1; the PDFs get 2).

Guards (each stops the run with a message, nothing is written):
  1. exactly 12 PDF tables, three per PDF, each of the statuses Final / Provisional / Estimated once;
  2. in every PDF table the country rows add up to the printed TOTAL (all four indicators);
  3. HO-W has a world total for every crop year of every sheet, 2012/13 onwards;
  4. HO-W rows (member rows excluded) add up to its world total within rounding (tolerance below), per sheet and crop year;
     the years that do not are listed;
  5. no EU member appears as a country with data in the detailed blocks after it joined (the EU row contains it; only
     Croatia 2012/13, before its accession in July 2013, is allowed);
  6. unique grain: source_file, crop_year, country_ioc, indicator.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

import duckdb
import pdfplumber
import xlrd

from .client import PROJECT_ROOT

IOC_DIR = PROJECT_ROOT / "data" / "raw" / "ioc"
OUT_FILE = PROJECT_ROOT / "data" / "marts" / "ioc_balance_versions.parquet"

FIRST_CROP_START = 2012                      # crop years 2012/13 onwards (D25 decision 3)
HOW_FILE = "HO-W.xls"
# (file, published date = server last-modified, source_priority: lower wins a tie on the date)
SOURCES = [
    (HOW_FILE, date(2025, 12, 19), 1),
    ("122-HO-2025.pdf", date(2025, 12, 19), 2),
    ("120-HO-2024.pdf", date(2024, 12, 16), 2),
    ("118-HO-2023.pdf", date(2023, 12, 13), 2),
    ("116-HO-2022.pdf", date(2022, 12, 15), 2),
]
PDF_STATUSES = ("Final", "Provisional", "Estimated")

SHEET_INDICATOR = ["P", "I", "E", "C"]       # sheet order of HO-W: Prod., Imp., Exp., Con.
PDF_INDICATOR = {"Production": "P", "Imports": "I", "Consumption": "C", "Exports": "E"}
HOW_ROW_YEARS, HOW_ROW_STATUS, HOW_FIRST_COL = 11, 12, 2   # 0-based
HOW_STATUS = {"": "Final", "(prov.)": "Provisional", "(prev.)": "Estimated"}

# Tolerance of guards 2 and 4, in kt: one rounding step of the source (HO-W rounds to 0.5 kt, the PDFs to 0.1 kt). Today both match exactly.
PDF_SUM_TOLERANCE_KT = 0.1
HOW_SUM_TOLERANCE_KT = 0.5

EU_MEMBER_NAMES = {
    "Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czech Republic", "Czechia", "Denmark", "Estonia", "Finland",
    "France", "Germany", "Greece", "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta",
    "Netherlands", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain", "Sweden",
}

# Detailed-block rows of a member state are legitimate only before it joined: Croatia joined on 1 July 2013, so its
# 2012/13 figure (4.0 kt) is outside the EU row. Last crop year (start year) allowed with data, per member.
MEMBER_LAST_OUTSIDE_START = {"Croatia": 2012, "Cyprus": 2003}

# Names as printed -> one name. Everything not listed keeps its printed (whitespace-cleaned) name.
NAME_ALIASES = {
    "E.U.": "EU", "E.U./28": "EU", "EU *": "EU",
    "U.S.A.": "USA",
    "Rusia": "Russia",
    "Turkey": "Türkiye", "Turkiye": "Türkiye", "T�rkiye": "Türkiye",
    "TOTAL": "World", "TOTAL MONDIAL WORLD": "World",
    "Other pr.coun.": "Other producing countries",
    "Oth.non-prod.": "Other non-producing countries",
    # HO-W rows whose columns 0 and 1 are swapped or misspelt in places (English name in column 0, French in column 1)
    "Azerbaïdjan": "Azerbaijan", "Azerba�djan": "Azerbaijan",
    "Bosnie-Herzégovine": "Bosnia and Herzegovina", "Bosnie-Herz�govine": "Bosnia and Herzegovina",
    "Bosnia and Herzegovine": "Bosnia and Herzegovina",
}


class IocError(Exception):
    """A guard failed: the message says which."""


def clean_name(raw: str) -> str:
    """Whitespace collapsed, footnote markers ('*', '(Q)') removed, aliases applied."""
    name = re.sub(r"\s+", " ", raw.replace("\xa0", " ")).strip()
    name = re.sub(r"\s*\((?:Q|\d+)\)$", "", name)
    name = re.sub(r"\s*\*$", "", name).strip()
    return NAME_ALIASES.get(name, name)


def crop_year_label(start: int) -> str:
    return f"{start}/{(start + 1) % 100:02d}"


def parse_how_year(label: str) -> int:
    """'1998/9' -> 1998 (the end part is shortened to its last digits); checks the label is consecutive years."""
    m = re.fullmatch(r"\s*(\d{4})/(\d{1,2})\s*", label)
    if not m:
        raise IocError(f"HO-W: unreadable crop year label {label!r}")
    start, tail = int(m.group(1)), m.group(2)
    if (start + 1) % (10 ** len(tail)) != int(tail):
        raise IocError(f"HO-W: crop year label {label!r} is not consecutive years")
    return start


# ---------------------------------------------------------------------------------------------------------------------
# HO-W.xls
# ---------------------------------------------------------------------------------------------------------------------

def read_how(path: Path) -> tuple[list[dict], dict]:
    """Rows of the four sheets (member rows and subtotals dropped) and the extras the guards need.

    Returns (records, info). A record is {crop_year, status, country_ioc, indicator, value_kt}. info["world"] maps
    (indicator, start year) -> world total, info["sum_rows"] maps (indicator, start year) -> sum of the kept rows."""
    book = xlrd.open_workbook(str(path))
    if len(book.sheet_names()) != 4:
        raise IocError(f"{path.name}: expected 4 sheets, found {book.sheet_names()}")
    records: list[dict] = []
    world: dict[tuple[str, int], float] = {}
    sum_rows: dict[tuple[str, int], float] = {}
    for sheet_index, indicator in enumerate(SHEET_INDICATOR):
        sheet = book.sheet_by_index(sheet_index)
        years = {}                      # column -> start year, only for crop years we keep
        status = {}
        for col in range(HOW_FIRST_COL, sheet.ncols):
            label = str(sheet.cell_value(HOW_ROW_YEARS, col)).strip()
            if not label:
                continue
            start = parse_how_year(label)
            if start >= FIRST_CROP_START:
                years[col] = start
                note = str(sheet.cell_value(HOW_ROW_STATUS, col)).strip()
                if note not in HOW_STATUS:
                    raise IocError(f"{path.name} {sheet.name.strip()}: unknown status mark {note!r} on {label}")
                status[col] = HOW_STATUS[note]

        # Segments separated by blank rows. A country segment followed by another country segment (not by a TOTAL row)
        # is the block of EU member rows of the Prod. sheet: dropped.
        segments: list[list[int]] = []
        current: list[int] = []
        for r in range(HOW_ROW_STATUS + 2, sheet.nrows):
            blank = all(str(sheet.cell_value(r, c)).strip() == "" for c in range(0, HOW_FIRST_COL))
            if blank:
                if current:
                    segments.append(current)
                    current = []
            else:
                current.append(r)
        if current:
            segments.append(current)

        def is_total(seg: list[int]) -> bool:
            return str(sheet.cell_value(seg[0], 0)).strip().upper().startswith("TOTAL")

        def has_numbers(seg: list[int]) -> bool:
            return any(isinstance(sheet.cell_value(r, c), (int, float)) for r in seg for c in range(HOW_FIRST_COL, sheet.ncols))

        kept_rows: list[int] = []
        world_row = None
        # Footnotes at the bottom (text only, no numbers) are skipped first, then totals, then the member block.
        segments = [seg for seg in segments if has_numbers(seg)]
        for i, seg in enumerate(segments):
            first = str(sheet.cell_value(seg[0], 0)).strip()
            if is_total(seg):
                if "MONDIAL" in first.upper():
                    world_row = seg[0]
                continue
            nxt = segments[i + 1] if i + 1 < len(segments) else None
            if nxt is not None and not is_total(nxt):
                members = {clean_name(str(sheet.cell_value(r, 1))) for r in seg}
                if not members <= EU_MEMBER_NAMES:
                    raise IocError(f"{path.name} {sheet.name.strip()}: first block is not EU members only: {sorted(members - EU_MEMBER_NAMES)}")
                continue
            kept_rows += seg
        if world_row is None:
            raise IocError(f"{path.name} {sheet.name.strip()}: no 'TOTAL MONDIAL WORLD' row")

        merged: dict[tuple[str, int], float] = {}
        for r in kept_rows:
            name = clean_name(str(sheet.cell_value(r, 1)))
            if not name:
                raise IocError(f"{path.name} {sheet.name.strip()} row {r}: empty name")
            for col, start in years.items():
                cell = sheet.cell_value(r, col)
                if cell == "":
                    continue                    # blank = not reported: no row
                if not isinstance(cell, (int, float)):
                    raise IocError(f"{path.name} {sheet.name.strip()} row {r} col {col}: not a number: {cell!r}")
                key = (name, start)
                if key in merged and merged[key] != float(cell):
                    raise IocError(f"{path.name} {sheet.name.strip()}: {name} {crop_year_label(start)} has two different values")
                merged[key] = float(cell)
        for (name, start), value in merged.items():
            if name in EU_MEMBER_NAMES and start > MEMBER_LAST_OUTSIDE_START.get(name, FIRST_CROP_START - 1):
                raise IocError(f"{path.name} {sheet.name.strip()}: EU member {name} has data in {crop_year_label(start)} in a detailed block")
            col = next(c for c, s in years.items() if s == start)
            records.append({"crop_year": crop_year_label(start), "status": status[col], "country_ioc": name,
                            "indicator": indicator, "value_kt": value})
            sum_rows[(indicator, start)] = sum_rows.get((indicator, start), 0.0) + value
        for col, start in years.items():
            cell = sheet.cell_value(world_row, col)
            if isinstance(cell, (int, float)):
                world[(indicator, start)] = float(cell)
                records.append({"crop_year": crop_year_label(start), "status": status[col], "country_ioc": "World",
                                "indicator": indicator, "value_kt": float(cell)})
    return records, {"world": world, "sum_rows": sum_rows}


def check_how(info: dict) -> None:
    """Guards 3 and 4."""
    years = range(FIRST_CROP_START, max(s for _, s in info["world"]) + 1)
    missing = [f"{ind} {crop_year_label(y)}" for ind in SHEET_INDICATOR for y in years if (ind, y) not in info["world"]]
    if missing:
        raise IocError(f"HO-W has no world total for: {', '.join(missing)}")
    off = []
    for ind in SHEET_INDICATOR:
        for y in years:
            diff = info["sum_rows"].get((ind, y), 0.0) - info["world"][(ind, y)]
            if abs(diff) > HOW_SUM_TOLERANCE_KT:
                off.append(f"{ind} {crop_year_label(y)} (rows {info['sum_rows'].get((ind, y), 0.0):,.1f} vs total {info['world'][(ind, y)]:,.1f})")
    if off:
        raise IocError(f"HO-W rows do not add up to the world total (tolerance {HOW_SUM_TOLERANCE_KT} kt) in: " + "; ".join(off))


# ---------------------------------------------------------------------------------------------------------------------
# PDFs
# ---------------------------------------------------------------------------------------------------------------------

NUMBER = re.compile(r"^\d{1,3}(?:[.,]\d{3})*[.,]\d$|^\d+[.,]\d$")
MARKER = re.compile(r"^[ab]\)$")
TABLE_HEAD = re.compile(r"(\d{4})\s*/\s*(\d{2})\s+crop\s+year\s*-\s*(Final|Provisional|Estimated)")


def parse_number(token: str) -> float:
    """'1.491,5' / '1,549.0' / '13,0' / '4.5' -> float. Every figure has exactly one decimal; the last separator is it."""
    if not NUMBER.match(token):
        raise IocError(f"unreadable number {token!r}")
    decimal = max(token.rfind("."), token.rfind(","))
    integer = re.sub(r"[.,]", "", token[:decimal])
    return float(f"{integer}.{token[decimal + 1:]}")


def page_lines(page) -> list[list[dict]]:
    """Words of the page grouped into lines by their vertical position (a gap under 3 points = same line)."""
    words = sorted(page.extract_words(), key=lambda w: (w["top"], w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(w["top"] - lines[-1][0]["top"]) < 3:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def read_pdf(path: Path) -> list[dict]:
    """Records of the three tables of one PDF, plus the printed TOTAL row per table (country_ioc 'World')."""
    with pdfplumber.open(str(path)) as pdf:
        if len(pdf.pages) != 1:
            raise IocError(f"{path.name}: expected 1 page, found {len(pdf.pages)}")
        lines = page_lines(pdf.pages[0])
    texts = [" ".join(w["text"] for w in line) for line in lines]
    heads = [(i, TABLE_HEAD.search(t)) for i, t in enumerate(texts)]
    heads = [(i, m) for i, m in heads if m]
    records: list[dict] = []
    for h, (i, m) in enumerate(heads):
        start_year, status = int(m.group(1)), m.group(3)
        if m.group(2) != f"{(start_year + 1) % 100:02d}":
            raise IocError(f"{path.name}: crop year {m.group(0)!r} is not consecutive years")
        end = heads[h + 1][0] if h + 1 < len(heads) else len(lines)
        # column header line: Production Imports Consumption Exports
        head_idx = next((j for j in range(i, end) if {"Production", "Imports", "Consumption", "Exports"} <= {w["text"] for w in lines[j]}), None)
        if head_idx is None:
            raise IocError(f"{path.name} {status}: no column header line")
        centers = {PDF_INDICATOR[w["text"]]: (w["x0"] + w["x1"]) / 2 for w in lines[head_idx] if w["text"] in PDF_INDICATOR}
        crop = crop_year_label(start_year)
        n_rows = 0
        for j in range(head_idx + 1, end):
            words = [w for w in lines[j] if not MARKER.match(w["text"])]
            nums = [w for w in words if NUMBER.match(w["text"])]
            name_words = [w["text"] for w in words if not NUMBER.match(w["text"])]
            if not nums or not name_words or name_words[0].startswith("*"):
                continue                # asterisk line, "Nil or under 300 tonnes", "Of which: Cyprus ..." footnotes have no 4 numbers
            if name_words[0] in ("0", "a)", "b)") or len(nums) != 4:
                if name_words[0] == "TOTAL" or (len(nums) in (1, 2, 3)):
                    raise IocError(f"{path.name} {status}: line with {len(nums)} numbers: {texts[j]!r}")
                continue
            name = clean_name(" ".join(name_words))
            taken: set[str] = set()
            for w in nums:
                centre = (w["x0"] + w["x1"]) / 2
                indicator = min(centers, key=lambda k: abs(centers[k] - centre))
                if indicator in taken:
                    raise IocError(f"{path.name} {status} {name}: two numbers in the {indicator} column: {texts[j]!r}")
                taken.add(indicator)
                records.append({"crop_year": crop, "status": status, "country_ioc": name, "indicator": indicator,
                                "value_kt": parse_number(w["text"])})
            n_rows += 1
            if name == "World":
                break                   # the TOTAL row ends the table; the lines below are footnotes
        if n_rows == 0:
            raise IocError(f"{path.name} {status}: no data rows")
    return records


def check_pdf_tables(path: Path, records: list[dict]) -> None:
    """Guards 1 and 2 for one PDF."""
    tables = {(r["crop_year"], r["status"]) for r in records}
    statuses = sorted(s for _, s in tables)
    if len(tables) != 3 or statuses != sorted(PDF_STATUSES):
        raise IocError(f"{path.name}: expected 3 tables (Final, Provisional, Estimated), found {sorted(tables)}")
    for crop, status in sorted(tables):
        for ind in "PIEC":
            rows = [r for r in records if r["crop_year"] == crop and r["status"] == status and r["indicator"] == ind]
            total = [r["value_kt"] for r in rows if r["country_ioc"] == "World"]
            if len(total) != 1:
                raise IocError(f"{path.name} {crop} {status} {ind}: {len(total)} TOTAL rows")
            parts = sum(r["value_kt"] for r in rows if r["country_ioc"] != "World")
            if abs(parts - total[0]) > PDF_SUM_TOLERANCE_KT:
                raise IocError(f"{path.name} {crop} {status} {ind}: country rows add up to {parts:,.1f}, printed TOTAL is {total[0]:,.1f}")


# ---------------------------------------------------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------------------------------------------------

def latest_run(ioc_dir: Path) -> Path:
    runs = sorted(p for p in ioc_dir.glob("run=*") if p.is_dir())
    if not runs:
        raise IocError(f"no run=* folder in {ioc_dir}")
    return runs[-1]


def build(run_dir: Path) -> list[dict]:
    rows: list[dict] = []
    n_pdf_tables = 0
    for file_name, published, priority in SOURCES:
        path = run_dir / file_name
        if not path.is_file():
            raise IocError(f"missing source file {path}")
        if file_name.endswith(".xls"):
            records, info = read_how(path)
            check_how(info)
            print(f"{file_name}: {len(records)} rows, crop years {crop_year_label(FIRST_CROP_START)} to "
                  f"{crop_year_label(max(s for _, s in info['world']))}; row sums match the world total within {HOW_SUM_TOLERANCE_KT} kt")
        else:
            records = read_pdf(path)
            check_pdf_tables(path, records)
            n_pdf_tables += len({(r["crop_year"], r["status"]) for r in records})
            print(f"{file_name}: {len(records)} rows, 3 tables, country rows add up to the printed TOTAL (4 indicators x 3 tables)")
        for r in records:
            if int(r["crop_year"][:4]) < FIRST_CROP_START:
                continue
            rows.append({"source_file": file_name, "published_date": published, "source_priority": priority, **r})
    if n_pdf_tables != 12:
        raise IocError(f"expected 12 PDF tables, found {n_pdf_tables}")
    seen: set[tuple] = set()
    for r in rows:
        key = (r["source_file"], r["crop_year"], r["country_ioc"], r["indicator"])
        if key in seen:
            raise IocError(f"duplicate grain {key}")
        seen.add(key)
    return rows


def write_parquet(rows: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(
        "create table v (source_file varchar, published_date date, source_priority integer, status varchar, "
        "crop_year varchar, country_ioc varchar, indicator varchar, value_kt double)"
    )
    cols = ["source_file", "published_date", "source_priority", "status", "crop_year", "country_ioc", "indicator", "value_kt"]
    con.executemany("insert into v values (?, ?, ?, ?, ?, ?, ?, ?)", [[r[c] for c in cols] for r in rows])
    con.execute(
        "copy (select * from v order by source_priority, source_file, crop_year, country_ioc, indicator) "
        f"to '{out.as_posix()}' (format parquet)"
    )


def main(argv: list[str]) -> int:
    run_dir, out = None, OUT_FILE
    args = list(argv)
    while args:
        flag = args.pop(0)
        if flag == "--run" and args:
            run_dir = Path(args.pop(0)).resolve()
        elif flag == "--out" and args:
            out = Path(args.pop(0)).resolve()
        else:
            print(f"unknown argument {flag!r}")
            return 2
    try:
        run_dir = run_dir or latest_run(IOC_DIR)
        print(f"reading {run_dir}")
        rows = build(run_dir)
    except IocError as error:
        print(f"IOC EXTRACTION FAILED: {error}")
        return 1
    write_parquet(rows, out)
    print(f"written: {out} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
