# Global olive oil trade: where the value is captured

A **Power BI storytelling dashboard** on the world olive oil trade, with **Tunisia** as a drill-down, built on a
**data pipeline written from scratch**: UN Comtrade API and International Olive Council (IOC) files → Python extractors →
dbt + DuckDB star schema → Parquet → Power Query → DAX → three report pages. The pipeline is orchestrated with Dagster
and checked by 118 dbt tests, an independent reconciliation and a pytest suite.

Power BI TP, Faculté des Sciences de Tunis, 2026. Every design choice is written down with its reasons in
[`DECISIONS.md`](DECISIONS.md) (D1 to D29); the original brief is [`olive-oil-bi-project.md`](olive-oil-bi-project.md).

> The charts and diagrams below are written in Mermaid. They render on GitHub; in VS Code use a Mermaid preview extension.

---

## Contents

1. [The question and the answer](#1-the-question-and-the-answer)
2. [The findings in charts](#2-the-findings-in-charts)
3. [The dashboard (3 pages)](#3-the-dashboard-3-pages)
4. [Architecture: from the API to the report](#4-architecture-from-the-api-to-the-report)
5. [Data sources](#5-data-sources)
6. [Who does what: dbt, Power Query, DAX](#6-who-does-what-dbt-power-query-dax)
7. [The data model (star schema)](#7-the-data-model-star-schema)
8. [How we know the numbers are right](#8-how-we-know-the-numbers-are-right)
9. [Orchestration and lineage (Dagster)](#9-orchestration-and-lineage-dagster)
10. [Run it yourself](#10-run-it-yourself)
11. [Repository map](#11-repository-map)
12. [Decision log](#12-decision-log)
13. [Limits, stated honestly](#13-limits-stated-honestly)

---

## 1. The question and the answer

**Question.** Tunisia and other "bulk origin" countries export olive oil in bulk; Italy and Spain buy it, bottle it and
re-export it. How big is the price gap between them, and how did the 2023-24 price spike change the market?

**Answers (HS 1509 olive oil, exports, nominal USD, 2012-2025):**

| # | Finding | Key number |
|---|---|---|
| 1 | Growth since 2022 is a **price effect**, not more oil: value went up while the estimated volume went down | value **$9.7bn → $15.3bn** (2022-2024), volume **-20.5%** |
| 2 | The price per kg was flat for ten years, then jumped with the Spanish droughts | about **$4/kg** (2012-2021) → **$6.51** (2023) → **$8.52** (2024) |
| 3 | The market is **very concentrated** | top 10 exporters = **96.4%**; Spain alone **36.6%** (2023) |
| 4 | Tunisian oil sells at a **persistent discount**, not at a "large multiple" | **22-49% below Italy** (2012-2022); Italy/Tunisia ratio peaks at **1.98**, never 2 |
| 5 | The gap survives a fair comparison: **same buyer, same grade** | the USA paid **$5.71/kg** for Tunisian extra virgin vs **$6.96** for Italian (**-18%**) |
| 6 | Tunisia's harvest **swings hard** from year to year | 70 to 440 kt; mean **225.5 kt**, standard deviation **109.7 kt** |
| 7 | Our trade figures **agree with the IOC** within the tolerance fixed in advance | **-3.7%** against a ±10% limit |

What the data does **not** prove: who captures the margin. Trade statistics show **prices at the border**, not profits,
so the dashboard always says "border price gap, not margin".

---

## 2. The findings in charts

All figures come from the Parquet marts and match [`powerbi/expected_values.md`](powerbi/expected_values.md), the file
every visual of the dashboard was checked against. 2025 is incomplete (98 reporting countries against 116 in 2024).

### 2.1 World olive oil exports rose sharply after 2022...

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#6B7F2A, #A0522D"}}}}%%
xychart-beta
    title "World olive oil exports, USD billion (2025 incomplete)"
    x-axis ["2012", "2013", "2014", "2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025*"]
    y-axis "USD bn" 0 --> 16
    bar [5.55, 6.68, 7.03, 7.31, 7.32, 8.15, 8.29, 6.91, 7.48, 8.46, 9.71, 11.88, 15.29, 11.01]
```

### 2.2 ...because the price rose, not the quantity

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#6B7F2A, #A0522D"}}}}%%
xychart-beta
    title "World export price, USD per kg"
    x-axis ["2012", "2013", "2014", "2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025*"]
    y-axis "USD / kg" 0 --> 9
    line [3.55, 4.01, 4.24, 4.02, 4.03, 4.64, 4.26, 3.91, 3.08, 3.93, 4.30, 6.51, 8.52, 6.28]
```

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#6B7F2A, #A0522D"}}}}%%
xychart-beta
    title "World export volume (estimate), thousand tonnes"
    x-axis ["2012", "2013", "2014", "2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025*"]
    y-axis "kt" 0 --> 2600
    line [1564, 1665, 1660, 1820, 1818, 1756, 1945, 1770, 2433, 2152, 2258, 1825, 1796, 1755]
```

The price only uses countries whose weights can be trusted (D9, D19); the volume is "implied" (value / world price, D23)
so that it does not dip when a big exporter reports no weight.

### 2.3 Five countries sell 85% of the world's olive oil

```mermaid
%%{init: {"themeVariables": {"pie1": "#556B2F", "pie2": "#6B8E23", "pie3": "#9ACD32", "pie4": "#A0522D", "pie5": "#C9A227", "pie6": "#8F9779", "pie7": "#D3D3C4", "pieStrokeColor": "#ffffff"}}}%%
pie showData
    title World export shares, 2023 (%)
    "Spain" : 36.57
    "Italy" : 18.60
    "Greece" : 10.63
    "Tunisia" : 10.17
    "Portugal" : 9.90
    "Türkiye" : 6.17
    "All others" : 7.96
```

The biggest flows of 2023 show the value chain: **Spain → Italy $970M**, **Greece → Italy $822M**, **Italy → USA $720M**,
Spain → USA $683M. Italy buys bulk oil, bottles it and re-exports it.

### 2.4 Tunisian oil always sells for less than Italian oil

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#6B7F2A, #A0522D"}}}}%%
xychart-beta
    title "Export price, USD per kg: Italy (olive, upper) vs Tunisia (brown, lower)"
    x-axis ["2012", "2013", "2014", "2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023e"]
    y-axis "USD / kg" 0 --> 8
    line [4.09, 4.99, 4.59, 4.98, 4.79, 5.68, 5.57, 4.88, 4.32, 5.14, 5.36, 7.77]
    line [2.45, 3.34, 3.06, 3.29, 3.73, 4.27, 3.67, 2.85, 2.19, 3.27, 3.85, 5.95]
```

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#6B7F2A, #A0522D"}}}}%%
xychart-beta
    title "Tunisia's discount vs Italy, % (1 - Tunisia price / Italy price)"
    x-axis ["2012", "2013", "2014", "2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023e"]
    y-axis "%" 0 --> 55
    bar [40.1, 33.1, 33.3, 33.9, 22.2, 24.8, 34.1, 41.5, 49.5, 36.4, 28.2, 23.4]
```

`2023e`: Tunisia reported a weight for only 36% of its 2023 exports, so its 2023 price is a **mirror estimate** (what its
buyers reported paying, $5.95/kg, D24). 2024 is left out: its weight is a UN estimate computed from an assumed price, so
using it to compare prices would be circular (D19). The test "is it a large multiple (2x or more)?" was fixed **before**
looking at the data (D8); the answer is no, so the dashboard reports a discount instead.

### 2.5 Tunisia: a volatile harvest and three big buyers

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#6B7F2A, #A0522D"}}}}%%
xychart-beta
    title "Tunisia olive oil production by crop year, kt (line = average 225.5)"
    x-axis ["12/13", "13/14", "14/15", "15/16", "16/17", "17/18", "18/19", "19/20", "20/21", "21/22", "22/23", "23/24", "24/25"]
    y-axis "kt" 0 --> 460
    bar [220, 70, 340, 140, 100, 325, 140, 440, 140, 240, 217, 220, 340]
    line [225.5, 225.5, 225.5, 225.5, 225.5, 225.5, 225.5, 225.5, 225.5, 225.5, 225.5, 225.5, 225.5]
```

The harvest changes direction in 9 of 11 years, which fits the alternate bearing of olive trees (the data alone does not
prove the cause). 2024/25 is provisional (IOC).

```mermaid
%%{init: {"themeVariables": {"pie1": "#556B2F", "pie2": "#6B8E23", "pie3": "#9ACD32", "pie4": "#A0522D", "pie5": "#C9A227", "pie6": "#8F9779", "pie7": "#D3D3C4", "pieStrokeColor": "#ffffff"}}}%%
pie showData
    title Tunisia's buyers, 2023 (USD M)
    "Spain" : 482.9
    "Italy" : 302.0
    "United States" : 220.8
    "All others" : 201.9
```

Three buyers take **83%**. Two of them, Spain and Italy, bottle and re-export.

---

## 3. The dashboard (3 pages)

The final report is **`powerbi/olive oil trade dashboard.pbix`**. It is in the repo (0.9 MB, D30); it reads the Parquet files
of `data/marts/` through one Power Query parameter, `DataFolder`.

| Page | Title | What it answers | Main visuals |
|---|---|---|---|
| 1 | **Global picture** | How much olive oil is traded, at what price, who sells to whom? | 4 KPI cards (value, like-for-like growth, price, weight coverage), value + volume combo chart, price line, top 10 exporters, treemap, top 20 flows table, year slicer, a 100% check card |
| 2 | **Where the money is captured** | Does Tunisian oil sell for less than Italian and Spanish oil? | export price lines (Tunisia, Italy, Spain), price ratio chart with a parity line, same-buyer/same-grade bars, Tunisia's destinations by region, price by trade role, discount cards |
| 3 | **Tunisia: harvest swings and who buys the oil** | How volatile is supply, who buys, do the records agree? | harvest columns with the average, a gauge (harvest vs the 10-year mean), IOC balance matrix, share of world kilos vs dollars, top buyers, the mirror gap (-20.9%) and reconciliation (-3.7%) cards |

```mermaid
flowchart LR
    P1["Page 1<br/>Global picture<br/><i>the market and the price spike</i>"] --> P2["Page 2<br/>Where the money is captured<br/><i>the origin price gap</i>"] --> P3["Page 3<br/>Tunisia drill-down<br/><i>harvest, buyers, record gaps</i>"]
```

About 89 DAX measures, organised in display folders. The ones to know:

| Measure type (brief §13) | Example in the model |
|---|---|
| Simple aggregate | `Value USD`, `Weight kt` |
| Non-additive ratio | `World unit value` = dollars / kilos, recomputed in every filter context, never summed |
| Time intelligence | `Value YoY % (like-for-like)`: only countries present in both years (2025: -19.2% instead of a fake -28.0%) |
| Rolling average | `Value 3y avg` |
| % of total with filter manipulation | `Share of world exports` (`ALL(dim_country)`), `Top 10 exporters share` |
| Headline measure | `Tunisia discount vs Italy`, `Italy / Tunisia price ratio` |
| Role switching | `Mirror unit value`: `TREATAS` moves the country onto `dim_partner` to read the buyers' side |
| Data-quality measure | `Coverage reported %`, `Mirror gap % 2023`, `Bilateral vs world total` |
| Volatility | `Tunisia harvest SD`, `Tunisia harvest CV` |
| KPI with a target | `Tunisia gauge value` / `target` (harvest vs mean of the 10 before) |

Speaker notes for every page and visual: [`powerbi/PRESENTATION.md`](powerbi/PRESENTATION.md). All measures as text:
[`powerbi/measures.dax`](powerbi/measures.dax). Step-by-step build guide: [`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md).

---

## 4. Architecture: from the API to the report

```mermaid
flowchart TB
    subgraph SRC["Step 1: Sources"]
        API["UN Comtrade API<br/>HS 1509 / 1510, yearly"]
        IOCF["IOC files<br/>HO-W.xls + 4 PDFs"]
        REF["Comtrade reporter list<br/>Reporters.json"]
    end

    subgraph PY["Step 2: Python extractors (src/oliveoil)"]
        PULL["pull.py + allowlist.py<br/>pre-flight checks, throttle, retries"]
        IOCX["ioc.py<br/>XLS + PDF parsing"]
    end

    subgraph RAW["Step 3: Raw landing zone (data/raw, immutable)"]
        RAWC["comtrade/run=timestamp/<br/>response.json.gz + _manifest.jsonl"]
        RAWI["ioc/run=timestamp/"]
    end

    GATE{"Step 4: Build guards<br/>hash, row count,<br/>completeness"}

    subgraph DBT["Step 5: dbt + DuckDB (transform/)"]
        STG["staging<br/>7 models"] --> INT["intermediate<br/>HS4/HS6 reconciliation"] --> MRT["marts<br/>2 facts + 3 dims"]
    end

    PARQ[("Step 6: data/marts/*.parquet<br/>6 files")]

    subgraph PBI["Step 7: Power BI (powerbi/)"]
        PQ["Power Query<br/>labels, regions, flags, dedup,<br/>year tables, newest IOC version"] --> MOD["Star schema<br/>11 relationships"] --> DAX["DAX<br/>~89 measures"] --> PAGES["3 report pages"]
    end

    API --> PULL --> RAWC
    REF --> RAWC
    IOCF --> RAWI --> IOCX
    RAWC --> GATE --> STG
    IOCX --> PARQ
    MRT --> PARQ --> PQ

    DAG(["Dagster runs steps 4 to 6<br/>and the checks (M6)"]) -.-> GATE
    DAG -.-> DBT
    DAG -.-> IOCX
```

Three rules hold the design together:

- **Raw is immutable.** Every API response is stored exactly as received, in a new `run=<timestamp>` folder with a
  manifest (hash, row count, status). Nothing is ever overwritten, so a revision by a country shows up as a new file (D4).
- **Guards before transforms.** A missing, changed or incomplete raw file stops the build before dbt reads anything (D5, D18).
- **The report never depends on the pipeline.** Power BI imports Parquet files. The `.pbix` works even if Python, dbt
  or Dagster is gone (brief §4).

---

## 5. Data sources

| Source | What it gives | How it is pulled | Volume |
|---|---|---|---|
| **UN Comtrade** (`comtradeapi.un.org`) | trade value (USD) and net weight (kg) per reporter, partner, HS code, flow, year | `uv run python -m oliveoil.pull <plan>`, free subscription key in `.env`, 5 s throttle | world level: every reporter, 2012-2025 (56 calls); bilateral: every reporter, 2023 (4 calls) |
| **International Olive Council** | production, imports, exports, consumption per country and crop year (kt) | `HO-W.xls` (Nov 2025) and the PDFs 116, 118, 120, 122, saved unchanged | 2,989 rows: every published version of every figure |
| **Comtrade reference** | reporter codes and names | `uv run python -m oliveoil.pull reference` | 1 file |

Scope choices: HS **1509** olive oil (1510 pomace oil is kept in the facts but out of the headline, D12), **exports**
(the seller's FOB side, so nothing is counted twice), **yearly** grain (D14), nominal USD.

---

## 6. Who does what: dbt, Power Query, DAX

The course grades Power Query work, so dbt deliberately does **not** hand over a finished model (D17).

```mermaid
flowchart LR
    D["<b>dbt</b> (tested, Parquet)<br/>• keys and codes<br/>• value_usd, net_weight_kg<br/>• weight_status: reported / estimated / missing<br/>• HS4 'not split by grade' line<br/>• grain, key and reconciliation tests"]
    Q["<b>Power Query</b> (graded cleaning)<br/>• display names, regions<br/>• is_eu, is_bulk_origin, trade role<br/>• drop 'World' and self-trade rows<br/>• missing weight stays empty, never 0<br/>• year and crop-year tables<br/>• keep the newest IOC version"]
    X["<b>DAX</b> (ratios and logic)<br/>• unit value = $ / kg<br/>• growth, 3-year average<br/>• shares, ranks, discounts<br/>• weight class per country-year"]
    D --> Q --> X
```

| Layer | Why it owns this |
|---|---|
| **dbt** | what must be right and tested: grain, keys, the HS4 = sum of lines reconciliation |
| **Power Query** | visible, step-by-step cleaning a reviewer can follow (named steps such as `DropWorldPartnerRows`, `KeepNewestVersion`, guard steps that stop the refresh) |
| **DAX** | ratios cannot be stored or summed: a price must be recomputed for every selection |

---

## 7. The data model (star schema)

Three fact tables share conformed dimensions. Every relationship is many-to-one, single direction.

```mermaid
erDiagram
    dim_country   ||--o{ fact_trade_world     : "reporter_code"
    dim_commodity ||--o{ fact_trade_world     : "commodity_code"
    dim_flow      ||--o{ fact_trade_world     : "flow_code"
    dim_year      ||--o{ fact_trade_world     : "year"
    dim_country   ||--o{ fact_trade_bilateral : "reporter_code"
    dim_partner   ||--o{ fact_trade_bilateral : "partner_code"
    dim_commodity ||--o{ fact_trade_bilateral : "commodity_code"
    dim_flow      ||--o{ fact_trade_bilateral : "flow_code"
    dim_year      ||--o{ fact_trade_bilateral : "year"
    dim_country   ||--o{ fact_balance         : "country_code"
    dim_crop_year ||--o{ fact_balance         : "crop_year"

    fact_trade_world {
        int reporter_code FK
        string commodity_code FK
        string flow_code FK
        int year FK
        double value_usd
        double net_weight_kg
        string weight_status
        bool is_hs4_remainder
    }
    fact_trade_bilateral {
        int reporter_code FK
        int partner_code FK
        string commodity_code FK
        string flow_code FK
        int year FK
        double value_usd
        double net_weight_kg
        string weight_status
    }
    fact_balance {
        int country_code FK
        string crop_year FK
        double production_kg
        double imports_kg
        double exports_kg
        double consumption_kg
    }
    dim_country {
        int code PK
        string iso3
        string display_label
        string region
        bool is_eu
        string trade_role
    }
    dim_partner {
        int code PK
        string display_label
        string region
    }
    dim_commodity {
        string commodity_code PK
        string heading
        string grade_group
    }
    dim_flow {
        string flow_code PK
        string flow_name
    }
    dim_year {
        int year PK
        string year_label
        bool is_incomplete
    }
    dim_crop_year {
        string crop_year PK
        date start_date
        date end_date
        bool is_estimate
    }
```

| Table | Grain | Rows | Built in |
|---|---|---|---|
| `fact_trade_world` | reporter × product × flow × year, 2012-2025 | 12,967 | dbt |
| `fact_trade_bilateral` | reporter × partner × product × flow, 2023 | 14,708 in the mart, 13,368 after Power Query drops the "World" and self-trade rows | dbt + Power Query |
| `fact_balance` | country × crop year (newest IOC version) | 500 | Power Query, from `ioc_balance_versions` (2,989 rows) |
| `dim_country` / `dim_partner` | country | 269 | dbt + Power Query (`dim_partner` is a Reference copy: Power BI allows one active relationship per table pair) |
| `dim_commodity` | HS6 line or "not split by grade" line | 10 | dbt (seed `commodity_map.csv`) |
| `dim_flow`, `dim_year`, `dim_crop_year` | flow, year, crop year | 2, 14, 14 | dbt, Power Query, Power Query |

Why two trade facts (D15): "World" rows are totals of the partner rows, so one table holding both would double every total
that forgets a filter. Why `dim_crop_year` is **not** linked to `dim_year` (D26): a harvest year runs 1 October to
30 September and crosses two calendar years.

---

## 8. How we know the numbers are right

Checks run at every layer; most of them would **stop** the build rather than let a wrong number through.

```mermaid
flowchart LR
    A["Pre-flight<br/>allowlist of codes and<br/>parameters (API silently<br/>ignores typos)"] --> B["Landing<br/>hash + row count<br/>in the manifest"]
    B --> C["Build guards<br/>every planned request<br/>has a good file"]
    C --> D["dbt tests<br/>118: grain, keys,<br/>HS4 = HS6 + remainder"]
    D --> E["Independent SQL<br/>expected.sql: every<br/>visual has a number"]
    E --> F["Reconciliation<br/>Comtrade vs IOC<br/>±10% fixed in advance"]
    F --> G["Power BI<br/>check card 100%,<br/>QA table 0 of 509 off"]
```

| Check | What it catches | Result |
|---|---|---|
| **dbt tests** (`dbt build`) | duplicate keys, orphan codes, HS4 totals that do not match their HS6 lines, invalid IOC values | **116 pass, 2 warnings** (known HS4/HS6 weight gaps, reported on purpose, D16) |
| **D26 reconciliation** | a modelling error in volumes: our 2023 export volume without intra-EU trade against the IOC's world exports | Comtrade **1,033.4 kt** vs IOC **1,073.4 kt** → **-3.7%** (limit ±10%) |
| **Expected values** ([`powerbi/reference/expected.sql`](powerbi/reference/expected.sql)) | a wrong DAX measure: every visual was compared with plain SQL that does not share code with the DAX | all matched; result in [`expected_values.md`](powerbi/expected_values.md) |
| **Bilateral total check** | forgetting to drop "World" rows in Power Query (it would double totals) | 100.0%; 0 of 509 country totals out of tolerance |
| **pytest** ([`tests/`](tests/test_orchestration.py)) | a pipeline change that moves a number | 14 tests: a full rebuild from raw gives marts **identical row by row** to the ones Power BI reads; a tampered raw file stops the build before dbt |
| **Self-checks** (`oliveoil.selfcheck`) | silent API failures (dropped codes, caps, bad manifests) | fake HTTP, no real calls |

Honest-data rules applied everywhere: a missing weight stays empty (never 0); prices only use countries whose weight is
reported (D9, D19); 2025 is greyed and labelled incomplete; growth is like-for-like.

---

## 9. Orchestration and lineage (Dagster)

The whole build is also an asset graph in **Dagster** (M6, D29): 24 assets, 85 asset checks (every dbt test plus the
reconciliation and the expected-values check). Short version of the graph:

```mermaid
flowchart LR
    raw["raw/comtrade<br/>raw/reference"]:::ext --> gate["comtrade_raw_gate"] --> dbt["dbt: seeds → staging →<br/>intermediate → marts<br/>(83 checks)"]
    rawi["raw/ioc"]:::ext --> ioc["ioc_balance_versions"]
    dbt --> chk["powerbi_expected_values<br/>D26 reconciliation (blocking)<br/>matches reference (warning)"]
    ioc --> chk
    dbt --> docs["dbt_docs_site"]
    dbt --> pbix["powerbi/olive_oil_trade<br/>(refreshed by hand)"]:::ext
    ioc --> pbix
    classDef ext stroke-dasharray: 5 5
```

The full, generated graph and a step-by-step explanation are in [`docs/LINEAGE.md`](docs/LINEAGE.md) (a test fails if
that page gets out of date). Dagster never calls the Comtrade API: pulls stay manual because of the free quota. An
optional sensor rebuilds when a new raw run folder appears.

---

## 10. Run it yourself

Needs Python 3.11 and [uv](https://docs.astral.sh/uv/). Windows commands shown; they are the same on macOS/Linux.

```powershell
uv sync
```

**Pull data** (only needed once; needs a free Comtrade key in a `.env` file at the repo root as `COMTRADE_API_KEY=...`):

```powershell
uv run python -m oliveoil.pull world --dry-run
```

```powershell
uv run python -m oliveoil.pull world
```

(plans: `world`, `bilateral`, `audit`, `reference`; the IOC files go by hand into `data/raw/ioc/run=<timestamp>/`.)

**Build the marts** (guards → IOC → dbt → `data/marts/*.parquet`), either plain:

```powershell
uv run python -m oliveoil.build
```

or with the Dagster UI (graph, runs, checks) at http://localhost:3000:

```powershell
uv run dagster dev
```

**Check everything** (offline, about 1 minute):

```powershell
uv run pytest
```

```powershell
uv run python powerbi/reference/run_expected.py
```

**Open the report:** `powerbi/olive oil trade dashboard.pbix` in Power BI Desktop. If the repo is somewhere else, change the
`DataFolder` parameter (Transform data → Manage parameters) to your `data/marts` folder, then Refresh.

Other tools: `oliveoil.profile` (the M1 weight gate queries), `oliveoil.checks audit|mirror` (informational audits),
`oliveoil.selfcheck`.

---

## 11. Repository map

```text
olive-oil-value-chain/
├── README.md                  this page
├── DECISIONS.md               every design decision, D1-D29, with options and reasons
├── olive-oil-bi-project.md    the original brief
├── src/oliveoil/              Python: extraction, guards, build
│   ├── client.py, allowlist.py, plans.py, pull.py, landing.py   Comtrade API → raw landing zone
│   ├── ioc.py                 IOC XLS + PDF parser
│   ├── profile.py, checks.py  weight gate and audits (SQL in sql/)
│   ├── build.py               guards + IOC + dbt, one command
│   ├── selfcheck.py           tests of the API guards (no network)
│   └── orchestrate/           Dagster definitions + lineage diagram generator
├── sql/                       profiling and audit queries (DuckDB over the raw files)
├── transform/                 dbt project: staging → intermediate → marts, seeds, tests
├── powerbi/
│   ├── olive oil trade dashboard.pbix   the final report (open in Power BI Desktop)
│   ├── queries/               every Power Query (M) query as text
│   ├── measures.dax           every DAX measure as text
│   ├── page3_model.tmdl       page 3 model (tables, relationships)
│   ├── reference/             independent SQL + scripts that produce expected_values.md
│   ├── expected_values.md     the numbers each visual was checked against
│   ├── BUILD_GUIDE.md         how the .pbix was built, click by click
│   └── PRESENTATION.md        what to say about each page and visual
├── presentation/              defense slides (EN, FR) and the revision guide
├── docs/LINEAGE.md            Dagster asset graph and how to run it
├── tests/                     pytest suite for the pipeline
└── data/                      not in git: raw/ (landing zone), warehouse.duckdb, marts/ (Parquet), reports/
```

---

## 12. Decision log

The project followed one loop per milestone: **decide → profile the data → implement → test → commit with the decision
written down**. The most important decisions:

| Decision | Choice | Why |
|---|---|---|
| D1, D14 | yearly data; world level 2012-2025 + bilateral 2023 | monthly data was missing for Tunisia; one clean grain |
| D4 | immutable `run=<timestamp>` raw folders with a manifest | revisions are visible; any file can be re-verified |
| D8 | the "large multiple" test fixed before seeing the data | avoids choosing the answer after the fact |
| D9, D19 | weight class per country-year; prices from reported weights only | a UN-estimated weight is computed from a price, so using it to compare prices is circular |
| D15 | two trade fact tables | a double count becomes impossible by construction |
| D16 | HS6 lines + an explicit "not split by grade" line | totals stay equal to what countries reported (Tunisia 2023 is 64% unsplit) |
| D17 | dbt / Power Query / DAX boundary | tested core in dbt, graded cleaning in Power Query, ratios in DAX |
| D23 | implied volume = value / world price | volume does not dip when a big exporter skips its weight |
| D24 | Tunisia 2023 price = mirror estimate, shown as a separate marker | Tunisia reported weight for only 36% of its value |
| D26 | keep every IOC version, pick the newest in Power Query; reconcile to ±10% | the IOC revises figures (Tunisia 2022/23: 180 → 217 kt) |
| D29 | Dagster orchestration, more tests, generated lineage | a portfolio layer that never touches the graded report |

<details>
<summary>All 29 decisions</summary>

D1 pull scope · D2 reporter scope · D3 commodity granularity and HS vintage · D4 raw-layer format · D5 empty and bad
responses · D6 classic vs full breakdown · D7 re-exports skipped · D8 framing of the central finding · D9 how the weight
gate is measured · D10 project setup · D11 extractor review fixes · D12 gate result, HS 1509 only · D13 audit and mirror
results · D14 yearly grain · D15 two trade facts · D16 HS6 + remainder line · D17 layer boundary · D18 build hardening ·
D19 world unit value and coverage · D20 page 1 scope · D21 Power Query work · D22 how M3 is built · D23 implied volume ·
D24 page 2 · D25 M5 scope · D26 M5 data model · D27 M5 results · D28 presentation and revision guide · D29 orchestration · D30 the final .pbix is tracked.

</details>

---

## 13. Limits, stated honestly

- **Border price gap, not margin.** Trade data cannot show who earns the profit; Italy's higher price can also reflect
  bottling, branding, grade mix and transport.
- **Bilateral data covers 2023 only** (D1); the same-buyer comparison and Tunisia's buyers are 2023 views.
- **Tunisia 2023 price is an estimate** (mirror), **Tunisia 2024 has no usable price** (UN-estimated weight).
- **2025 is incomplete** (98 reporters) and flagged everywhere.
- **The records do not agree:** in 2023 Tunisia reports $1,207.6M of exports, its 76 buyers report $954.7M (-20.9%).
  The dashboard shows the gap and does not claim a cause.
- **Nominal USD**, no inflation or exchange-rate adjustment.
- The reconciliation compares a calendar year with parts of two crop years and assumes even monthly trade; whether IOC
  balances include pomace oil is unknown.
