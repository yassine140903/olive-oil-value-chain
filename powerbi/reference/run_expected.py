"""Run powerbi/reference/expected.sql against data/marts/*.parquet and print / write the expected values as markdown.

Run from the repo root:
    uv run python powerbi/reference/run_expected.py            # print to the terminal
    uv run python powerbi/reference/run_expected.py --write    # also write powerbi/expected_values.md

Reads only the local Parquet marts (no network, nothing else). The SQL is deliberately independent of the DAX.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SQL_FILE = HERE / "expected.sql"
OUT_FILE = REPO / "powerbi" / "expected_values.md"

# Text printed above each table in expected_values.md (block name -> note). Blocks without a note get none.
NOTES: dict[str, str] = {
    "world_exports": (
        "Visual V1: world export value (columns) and implied volume (line). `value_usd` = [Value USD]; `implied_volume_kg` = "
        "[Implied volume kg] = world export value / [World unit value] (D19), an estimate; `weight_kg` = [Weight kg], the plain sum of the "
        "weights that exist (it dips in years where a big exporter has no usable weight, so it is NOT the V1 line; shown for the tooltip "
        "and for comparison). `reporters` = reporters with HS 1509 export lines that year."
    ),
    "world_uv": (
        "Visual: world unit value line and the coverage card. `world_uv_usd_per_kg` = [World unit value] (D19). "
        "`pct_value_*` = [Coverage reported %], [Coverage estimated %], [Coverage missing %]; the three add up to 100%. The `n_*` columns are the "
        "number of reporters in each D9 class (used by the class matrix)."
    ),
    "world_uv_reported_only": "For comparison only: the unit value if estimated weights were excluded (D19 rejects this).",
    "yoy": (
        "Visual: YoY card / tooltip. `yoy_like_for_like` = [Value YoY % (like-for-like)], `yoy_plain` = [Value YoY % (all reporters)]. "
        "`common_reporters` = reporters with value in both years."
    ),
    "avg3": "[Value 3y avg]: blank for the first two years.",
    "top10_2023": "Visual: top 10 exporters bar, year 2023. `share_of_world` = [Share of world exports].",
    "top10_total": "Card [Top 10 exporters share], year 2023.",
    "top10_all_years": "[Top 10 exporters share] for every year.",
    "check_totals": (
        "Table `check_bilateral_totals` (D21), summarised. Expectation: World rows equal the partner sum, so every difference is rounding only."
    ),
    "bilateral_rows": "Row counts of the two named drop steps in `fact_trade_bilateral` (World first, then self-trade).",
    "bilateral_vs_world": (
        "[Bilateral vs world total] card, year 2023, per flow and heading. About 100% after both drops. `ratio_if_world_drop_forgotten` shows "
        "what the card would read if the partner = World drop were missed (about 200%)."
    ),
    "top20_flows": (
        "Visual: top 20 bilateral flows, flow = Export, heading 1509, year 2023, after the World and self-trade drops. "
        "`value_usd` = [Bilateral value USD]; rank = [Bilateral flow rank]."
    ),
    "top20_sum": "Combined size of the 20 flows.",
    "gate_cross_check": "Cross-check of the SQL class logic against the M1 gate result in DECISIONS D12. The values should match what D12 reports.",
    "class_chart_reporters": "[Weight class] and the single-country unit value per year for the five chart reporters.",
    "tunisia_2023_single": "Tunisia 2023 on its own: class `missing`, so [World unit value] is blank in a Tunisia-only context.",
    "reporters_per_year": "Reporters per year with HS 1509 export value: the footnote about 2025.",
    # Page 2 (M4, D8 / D19 / D24)
    "p2_price_gap": (
        "Visuals: price chart (Tunisia, Italy, Spain export unit value), ratio chart and the discount card. `*_uv_per_kg` = [Tunisia export price], "
        "[Italy export price], [Spain export price]: the exporter's own unit value when its D9 class is reported, otherwise the 2023 mirror "
        "estimate (importers' reports, reported weights only), otherwise blank. Estimated-class years (Tunisia 2024) are left out (D19). "
        "`tunisia_source` = [Tunisia price source]. `italy_over_tunisia` / `spain_over_tunisia` = [Italy / Tunisia price ratio] / [Spain / Tunisia "
        "price ratio] (plain ratios, e.g. 1.670 = 1.67 times; D8 test: below about 1.5 in every year drops the 'large multiple' framing). "
        "`*_discount_*_pct` = [Tunisia discount vs Italy] / [Tunisia discount vs Spain] = 1 - Tunisia / hub. Border price gap, not margin."
    ),
    "p2_tunisia_mirror": (
        "[Mirror unit value] for Tunisia: bilateral data exists for 2023 only. Value and weight of the importers' reported-weight lines; "
        "D24 states 5.95 USD/kg (869.6M USD / 146.0 kt), the same figure as in D13."
    ),
    "p2_same_border": (
        "Visual: same-border bars, 2023, HS 150920 (extra virgin), importer on the axis, origin in the legend. `*_uv_per_kg` = [Import unit value "
        "(reported weights)] by origin; `discount_vs_italy_pct` = [Same-border discount vs Italy]. Blank where the origin has no reported-weight line "
        "at that importer (the Spain bar is empty at the USA)."
    ),
    "p2_same_border_importers": (
        "Check of the choice of the six importers: the largest importers of Tunisian HS 150920 in 2023 with the weight status of the Tunisian, "
        "Italian and Spanish lines. The six used are those reporting weights for both Tunisian and Italian oil."
    ),
    "p2_regions": (
        "Visual: Tunisia destinations by region, 2023, HS 1509, exports, partner World and self-trade dropped. `value_usd` = [Bilateral value USD] "
        "by dim_country[region] of the destination (dim_partner side); `share_of_tunisia_exports` = [Share of exporter's exports]."
    ),
    "p2_roles_2023": (
        "Export unit value by dim_country[trade_role], 2023, HS 1509: group unit value per D19 (reported and estimated class only). "
        "Tunisia 2023 is class missing, so Bulk origin here is the other bulk origins."
    ),
    # Page 3 (M5, D25 / D26)
    "p3_dedup": (
        "Version choice of `fact_balance.pq`: the newest version per country and crop year (latest `published_date`, on a tie HO-W). "
        "`rows_from_pdf` is 0 because HO-W (2025-12-19) is at least as new as every PDF and wins the tie with PDF 122 (same date). The PDF residual "
        "'Other countries' is dropped (HO-W lists those countries in detail). `duplicate_grain_rows` must be 0."
    ),
    "p3_unmapped": "Names in `ioc_balance_versions.parquet` that `ioc_country_map.pq` does not list. Must be empty (Power Query stops the refresh otherwise).",
    "p3_tunisia_revisions": (
        "Tunisia across the published versions: production 2022/23 was 180, 180, then 217 (1,000 t); exports 2024/25 were 310 (estimate), 275 (provisional, "
        "PDF 122 and HO-W). Only the newest version reaches `fact_balance`."
    ),
    "p3_tunisia_balance": (
        "Table / matrix: Tunisia balance after the newest-version rule, kt (1,000 t). `harvest_change_pct` = [Tunisia harvest change %]. "
        "2024/25 is provisional, 2025/26 an estimate (greyed; not in volatility or gauge)."
    ),
    "p3_world_production": "The World row of the IOC (`is_total`): world balances, kt. `[Reconciliation IOC 2023 kt]` reads its exports. D26 anchors: production 2022/23 2,760, 2023/24 2,589, 2024/25 3,572.",
    "p3_volatility": (
        "Cards: [Tunisia harvest mean], [Tunisia harvest SD] (sample, n - 1), [Tunisia harvest CV] over the 13 crop years 2012/13 to 2024/25 "
        "(2025/26 is an estimate and left out)."
    ),
    "p3_gauge": (
        "Gauge: [Tunisia gauge value] (production of the crop year in view; default 2023/24, final) against [Tunisia gauge target] (mean of the "
        "previous 10 harvests, 2013/14 to 2022/23). `vs_target_pct` = [Tunisia gauge vs target %]."
    ),
    "p3_components": (
        "No double count: all rows except World add up to the World row of the same crop year (EU is one row, its members are not listed). "
        "Differences are rounding only. This is what [Production kt] etc. rely on when they sum 'country' rows only."
    ),
    "p3_matrix": "Matrix: [Production kt] by crop year for EU, World and the ten biggest 2023/24 producers (kt). 2025/26 is an estimate (greyed in the report).",
    "p3_mirror_gap": (
        "Card: [Mirror gap % 2023]. `mirror_usd` = [Mirror imports from Tunisia 2023 USD], `reported_usd` = [Tunisia reported exports 2023 USD] (Tunisia's own "
        "export report, HS 1509). Importers' reports record less than Tunisia says it exports (D13 figures: 954.66M against 1,207.6M USD)."
    ),
    "p3_shares": (
        "Visual: Tunisia share of world export dollars against kilos, 2012-2025. `share_value_pct` = [Tunisia share of world export value], "
        "`share_kilos_pct` = [Tunisia share of world export kilos] = [Tunisia export kg] / [Implied volume kg] (D23). Tunisia kilos use its own weight only "
        "when its class is reported, the labelled mirror estimate for 2023 only (D24), and are blank otherwise (2024: UN-estimated weight, left out as in D19/D24; 2025: no data). "
        "The world implied volume still counts estimated weights (D23). `tunisia_kilos_source` = [Tunisia kilos source]."
    ),
    "p3_reconciliation": (
        "D26 reconciliation, computed once with the tolerance fixed in advance (+/-10%): Comtrade 2023 exports HS 1509 without intra-EU trade as an implied "
        "volume (D23) against 3/4 of IOC 2022/23 plus 1/4 of 2023/24 world exports (kt). Measures: [Reconciliation Comtrade 2023 kt], [Reconciliation IOC 2023 kt], "
        "[Reconciliation difference %], [Reconciliation result]. Nothing was tuned to pass. Assumes even monthly trade; whether IOC balances include pomace oil is unknown."
    ),
    "p3_reconciliation_context": (
        "Context only, not a second test: how much the intra-EU removal and the choice of side (exporters' or importers' reports) move the difference."
    ),
}

# Heading printed before a block (page 2 starts a new part of the same file, after the page-1 tables).
SECTION_HEADS: dict[str, str] = {
    "p2_price_gap": (
        "# Expected values for page 2 (M4): where the money is captured\n\n"
        "Computed by the `p2_*` blocks of `powerbi/reference/expected.sql` from the marts and the D9 class table, without DAX. "
        "Region map and trade roles are copied from `powerbi/queries/dim_country.pq` (D24). Unit values in USD per kg; ratios are plain "
        "multiples (1.500 = 1.5 times); discounts and shares in %.\n"
    ),
    "p3_dedup": (
        "# Expected values for page 3 (M5): Tunisia and the IOC balances\n\n"
        "Computed by the `p3_*` blocks of `powerbi/reference/expected.sql` from `data/marts/ioc_balance_versions.parquet` (`uv run python -m oliveoil.ioc`) and the "
        "Comtrade marts, without DAX and without Power Query: the version choice, the name mapping and the drops are re-implemented in SQL. IOC figures are in "
        "1,000 tonnes (kt), crop years 1 October to 30 September. Tunisia anchors (D26): production 2012/13 to 2024/25 = 220, 70, 340, 140, 100, 325, 140, 440, 140, 240, "
        "217, 220, 340; mean 225.5, sample SD 109.7; world production 2022/23 2,760, 2023/24 2,589, 2024/25 3,572; gauge 2023/24 = 220 against 215.2.\n"
    ),
}

PREFACE = """# Expected values for page 1 (M3)

Generated by `uv run python powerbi/reference/run_expected.py --write` from `powerbi/reference/expected.sql`.
The SQL reads `data/marts/*.parquet` directly and re-implements the D9 class, D19 unit value and D20 like-for-like growth
without any DAX, so it is an independent check of `measures.dax`. Scope of every table: **HS heading 1509** (HS6 lines plus
the "1509 not split by grade" line), **exports (X)** unless stated. Nominal USD. Values in million USD (M), weights in
thousand tonnes (kt = million kg), unit values in USD per kg.

How to use: set the page filters of the guide, pick the year in the visual, and compare. A difference of more than rounding
(about 0.1 in the last shown digit) means the model, a relationship, a filter or a measure is wrong.

Things to know before comparing (true for the data of the 19 Nov 2026 pull, run=20261119T085642Z; re-run the script after a re-pull):
- The world unit value only uses reporter-years whose D9 class is reported or estimated (D19). In years where a big exporter is
  class "missing" it drops out, and the world unit value then moves with the country mix, not only with prices: Spain is missing
  in 2012, 2014, 2019 and 2025 (coverage 23%, 80%, 81%, 98.4%), Portugal in 2019, Tunisia in 2023. Read the unit value next to the
  coverage card: the `pct_value_missing` column says how much value is left out each year.
- The plain weight sum ([Weight kg]) has the same gaps, so it dips in those years. The V1 line therefore uses the implied volume
  ([Implied volume kg] = world value / world unit value), an estimate that prices all value at the unit value of the reporter-years with usable weight.
- Top 10 exporters hold about 96% of world exports every year, so the "top 10" share is nearly constant. The ranking is what carries information.
"""


def load_blocks(text: str) -> list[tuple[str, str, str]]:
    """Return (name, title, sql) per '-- @name: title' block."""
    parts = re.split(r"^-- @(\w+):\s*(.*)$", text, flags=re.M)
    blocks = []
    for i in range(1, len(parts), 3):
        blocks.append((parts[i], parts[i + 1].strip(), parts[i + 2]))
    return blocks


def split_statements(sql: str) -> list[str]:
    cleaned = "\n".join(re.sub(r"--.*$", "", line) for line in sql.splitlines())
    return [s.strip() for s in cleaned.split(";") if s.strip()]


def fmt(col: str, v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        c = col.lower()
        if "per_kg" in c:
            return f"{v:.2f}"
        if any(k in c for k in ("share", "pct", "yoy", "ratio", "coverage")):
            return f"{100 * v:.2f}%"
        if "weight" in c or "volume" in c:
            return f"{v / 1e6:,.1f}"
        if "usd" in c or c in ("value", "value_all", "prev_value_all", "cur_common", "prev_common", "avg_3y", "weighted_value", "total_value"):
            return f"{v / 1e6:,.1f}"
        return f"{v:,.3f}"
    return str(v)


def header(col: str) -> str:
    c = col.lower()
    if "per_kg" in c:
        return f"{col} (USD/kg)"
    if any(k in c for k in ("share", "pct", "yoy", "ratio", "coverage")):
        return f"{col} (%)"
    if "weight" in c or "volume" in c:
        return f"{col} (kt)"
    if "usd" in c or c in ("value", "value_all", "prev_value_all", "cur_common", "prev_common", "avg_3y", "weighted_value", "total_value"):
        return f"{col} (M)"
    return col


def to_markdown(cols: list[str], rows: list[tuple]) -> str:
    out = ["| " + " | ".join(header(c) for c in cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for r in rows:
        out.append("| " + " | ".join(fmt(c, v) for c, v in zip(cols, r)) + " |")
    return "\n".join(out)


def run_blocks(marts_dir: Path | None = None) -> list[tuple[str, str, list[str], list[tuple]]]:
    """Run every block of expected.sql; return (name, title, columns, rows) of each block that shows a table.
    marts_dir: folder holding the Parquet marts (default: data/marts of the repo). Used by the M6 Dagster asset too."""
    marts = (marts_dir or REPO / "data" / "marts").resolve().as_posix()
    text = SQL_FILE.read_text(encoding="utf-8").replace("read_parquet('data/marts/", f"read_parquet('{marts}/")
    con = duckdb.connect()
    out = []
    for name, title, sql in load_blocks(text):
        result = None
        for s in split_statements(sql):
            rel = con.sql(s)
            if rel is not None:
                result = rel
        if result is None or name in ("setup", "p3_setup"):
            continue
        out.append((name, title, [d[0] for d in result.description], result.fetchall()))
    return out


def render(blocks: list[tuple[str, str, list[str], list[tuple]]]) -> str:
    """The expected_values.md text for the output of run_blocks."""
    md = [PREFACE]
    for name, title, cols, rows in blocks:
        if name in SECTION_HEADS:
            md.append(SECTION_HEADS[name])
        md.append(f"## {title}\n")
        if name in NOTES:
            md.append(NOTES[name] + "\n")
        md.append(to_markdown(cols, rows) + "\n")
    return "\n".join(md)


def main() -> int:
    write = "--write" in sys.argv[1:]
    text = render(run_blocks())
    print(text)
    if write:
        OUT_FILE.write_text(text, encoding="utf-8")
        print(f"\nwritten: {OUT_FILE}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
