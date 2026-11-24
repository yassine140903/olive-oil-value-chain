# Revision guide: olive oil Power BI project

For you, not for the professor. Read part A first, then B (what to say), then C (the ETL). Parts 1 to 7 are the details.

## A. The whole project in one minute

1. **Question:** does Tunisian olive oil sell for less, and can the data show it?
2. **Data:** UN Comtrade (trade) and the International Olive Council, IOC (harvests).
3. **Pipeline:** Python downloads and keeps raw files, dbt and DuckDB clean and test them, Power BI imports Parquet files.
4. **Report:** Power Query, a star schema, 89 measures, three pages.
5. **Answer:** Tunisian oil is priced **22 to 49% below Italian oil at the border** (2012-2023; 2023 is an estimate), the harvest swings by about half its average, and three buyers take 83% of 2023 exports.

**Never say:**

- "Italy captures the value" or "Italy earns the margin": the data shows border prices, not profits.
- "A large multiple": the Italy/Tunisia ratio peaks at 1.98, below the limit of 2 fixed in advance.
- "Volume stayed flat in 2022-2024": the estimated volume fell 20.5% (2,258 to 1,796 kt).
- "The crop year moved to September": the 12 IOC tables (2020/21-2025/26) say 1 October to 30 September.
- "The PDFs gave more data": they prove the revisions; all 500 rows of `fact_balance` come from the Excel file.
- "Trees alternate, the data proves it": the pattern fits, the cause is not proven.

## B. What to say on each slide

### Slide 1. Olive oil: from the harvest to the border price

Good morning. My project studies the world olive oil trade and what Tunisia gets from it, with a three-page Power BI report.

### Slide 2. Does Tunisian oil sell for less, and can the data show it?

The question comes first. The answer is yes, at the border: Tunisia's export price is 22 to 49 percent below Italy's in 2012-2023, 23 percent in 2023 as an estimate. It is not a large multiple: the Italy to Tunisia ratio peaks at 1.98, never 2. I measure border prices, not profits. The harvest swings by about half its average, and Tunisia has a larger share of world kilos than of dollars in every usable year.

### Slide 3. Two official sources, two different calendars

Comtrade gives trade by calendar year: values and weights, by country and by partner. The International Olive Council gives production, imports, exports and consumption per harvest year, 1 October to 30 September. A harvest year crosses two calendar years, so I never link the two calendars with a relationship.

### Slide 4. ETL 1: getting the data without trusting it blindly

Every request is checked against a list of allowed values before it is sent, because the API silently ignores a wrong value and returns something else. Each response is stored exactly as received, compressed, and never overwritten. A log keeps what was asked, the answer and a fingerprint of the data. 60 planned requests give the world and bilateral data. The IOC files were saved unchanged too.

### Slide 5. ETL 2: from raw files to a clean star schema

dbt with DuckDB turns raw answers into tables in three layers. Staging cleans and types, intermediate checks that the detail adds up to the heading total, marts are the star schema. Today's test run: 81 of 83 tests pass, none fail, and 2 are known warnings about weights that do not add up. The result is Parquet files that Power BI imports. dbt guarantees keys and totals; cleaning choices visible to the user stay in Power Query.

### Slide 6. Power Query: the cleaning inside the report

This is the graded part of the preparation. Point at three steps: dropping World partner rows, which would double every total; turning zero weights into empty, because a missing weight is not zero; and keeping only the newest IOC version, which takes 812 country-year-file rows to 500.

### Slide 7. The model: three fact tables sharing dimensions

Three facts at different grains: world trade by country, product, flow and year; bilateral trade adds the partner; IOC balance is country and crop year. Eleven one-to-many relationships, single direction. dim_partner is a copy of dim_country because the bilateral fact needs two countries. Crop year is not linked to calendar year.

### Slide 8. Six measures carry the story

A measure is recalculated for whatever is on screen. Price is never stored or summed: always total dollars over total kilos. The ALL function keeps the true world total when a chart shows only ten countries. The full file has 89 measures; most are helpers.

### Slide 9. Page 1: prices drove the rise, not volume

World exports rose from 9.7 to 15.3 billion dollars between 2022 and 2024, while the estimated volume fell from 2,258 to 1,796 thousand tonnes. The price per kilo went from 4.30 to 8.52. Spain alone is 36.6 percent of 2023 exports and the top ten hold 96 percent. The volume is an estimate: value divided by price. The 100 percent card proves nothing is counted twice.

### Slide 10. Page 2: a discount, not a large multiple

The slide title is the result of a test fixed before seeing the data: a large multiple needed a ratio of 2 or more. It peaks at 1.98, so I report a discount. The same-border chart compares the same grade in the same market: Canada is the exception. Tunisia 2023 is an estimate from importers' reports; 2024 is left out. Border price gap, not margin.

### Slide 11. Page 3: big swings, few buyers, records that differ

The harvest moves between 70 and 440 thousand tonnes, changing direction in 9 of 11 chances. Tunisia's share of kilos is above its share of dollars in every usable year, 2012 to 2023. Buyers report 20.9 percent less than Tunisia in 2023; I show the gap and do not claim a cause. The gauge compares 220 with the average of the previous ten harvests, 215.2.

### Slide 12. How far to trust it, and what it says

Finish with the checks, then the limits. Comtrade against IOC, outside intra-EU trade, differs by 3.7 percent, inside a 10 percent limit fixed before computing. It is a rough check: it assumes even monthly trade and IOC may include pomace oil. Do not claim that Italy earns the margin, or that the harvest cycle is proven.


## C. The ETL pipeline, step by step

**In one sentence:** Python **extracts** and protects the raw answers, dbt **transforms** them into tested tables, and the result is **loaded** into Power BI as Parquet files.

```
UN Comtrade API ---> raw JSON (kept unchanged) ---> dbt: staging -> intermediate -> marts ---> Parquet --+
IOC files (1 xls, 4 pdf) ---> raw files ---> Python extractor (every version kept) ---> Parquet ---------+--> Power Query -> model -> DAX -> pages
```

### C.1 Extract: Comtrade (folder `src/oliveoil`)

| Step | What happens | Why |
|---|---|---|
| `allowlist.py` | checks every parameter before the call: known names, flows X and M, years 2012-2025, known product codes | the API **silently ignores** a bad value inside a list and an unknown parameter |
| `plans.py` | lists the calls: 56 world + 4 bilateral = **60** | one call per product level, flow and year |
| `client.py` | sends calls with a key from `.env`, 5 seconds apart, 3 attempts, timeout | free key: 500 calls a day, 100,000 rows per call |
| test call | one known-good request starts each run (Italy 2023) | if it returns nothing, something is wrong |
| `landing.py` | saves each answer as received, compressed, in `run=<time>` folders, never overwritten | raw data is the proof of what Comtrade said that day |
| manifest | one line per call: request, HTTP status, row count, hash, also for failures | a hash shows if a file changed |

- A **zero-row** answer is kept and recorded: "no data" is not "zero trade".
- A `plus` audit checked that the simple totals equal the detailed breakdowns: 0 mismatches.
- **Weight gate:** before building, we measured which countries report weights. Result: pass for HS 1509 (Tunisia and Italy together for 11 years).

### C.2 Extract: IOC

- Seven files were downloaded once, by command, from internationaloliveoil.org and saved unchanged; **five are used** (`HO-W.xls` and four PDFs).
- `ioc.py` reads the Excel sheets and the PDFs (**word position**, because plain text extraction scrambles the columns).
- It stops if a PDF table does not add up to its printed total, if a year or a world total is missing, or if a row is duplicated.
- It keeps **every published version** (2,989 rows) with file name, publication date and status. Publication date is the server's date.
- Dropped on purpose: EU member rows (placeholder values) and subtotals. Two downloaded files are not used, `statistics.xlsx` mixes the EU with its members.

### C.3 Transform: dbt + DuckDB (folder `transform`)

| Layer | What it does |
|---|---|
| staging | reads only files whose log says ok, keeps clean total rows, marks weights as reported, estimated or missing |
| intermediate | compares the four-digit heading with the six-digit codes |
| marts | `fact_trade_world` (12,967 rows), `fact_trade_bilateral` (14,708 rows before Power Query), `dim_country`, `dim_commodity`, `dim_flow` |

- **Not split by grade:** when a country's heading total is larger than the sum of its codes, one extra line holds the difference, without a weight, so totals stay equal to what was reported.
- **83 tests:** 81 pass, 0 fail, **2 known warnings** (39 world and 73 bilateral cases where the heading's weight is above the sum of its codes; the values match). Run on 24 November 2026.
- `build.py` verifies raw files first and refuses to build if one is missing or changed.

### C.4 Load: Parquet to Power BI

- dbt writes the marts to `data/marts/*.parquet`; the IOC extractor writes there too. Power BI **imports** them (no live connection).
- The `DataFolder` parameter gives the folder, so it must be changed to refresh on another computer.
- **Boundary:** dbt guarantees keys, weight status and tested totals. Power Query does labels, regions, duplicates, missing values and date tables. DAX does prices, shares and growth, because ratios depend on the filter.

### C.5 Likely ETL questions

1. **"Why not use Power Query for everything?"** It has no tests or version history, and API calls need key, pause and retry. Power Query still does the cleaning the user sees.
2. **"Why DuckDB and Parquet?"** Free, local, fast, and Power BI reads Parquet directly.
3. **"Why keep the raw files?"** To prove what the source said, and to rebuild without calling the API again.
4. **"How do you know nothing was lost?"** 60 requests are checked as present, hashes are compared, and totals are tested against the reported heading.
5. **"Is it automated?"** It runs by command. Scheduling (Dagster) is not built.
6. **"Why is there no IOC API step?"** They are a few public files that change once a year, and we found no data service.


## 1. The story in one minute

- **Question:** how much olive oil does the world trade, at what price, and who sells to whom?
- **Scope:** HS 1509 olive oil only, **exports only** (every trade is reported twice, by seller and buyer: we use the seller's side,
  valued FOB, so nothing is counted twice), nominal USD, UN Comtrade data, 2012-2025.
- **Main findings:**
  1. World exports grew from **$9.7bn (2022) to $15.3bn (2024)**, while the estimated **volume fell** (2,258 to 1,796 kt, -20.5%): the growth is a **price effect**
     (droughts in Spain in 2022/23 and 2023/24), not more oil sold.
  2. The price per kg went from about **$4 (2012-2021)** to **$6.51 (2023)** and **$8.52 (2024)**; 2025 (incomplete) suggests it is easing (**$6.28**).
  3. The market is **very concentrated**: the top 10 exporters hold **96%**; Spain alone **36.6%** (41% in 2024).
  4. **Value chain:** Spain and Greece sell bulk oil to **Italy**, which bottles and **re-exports** (Italy to the USA is the 3rd largest flow).
- **Honesty about data:** 2025 is incomplete and flagged everywhere; prices use only countries with trustworthy weight data, and a
  coverage card shows how much of the trade that is.

---

## 2. The data model (how the data gets in)

```
UN Comtrade API -> raw files -> dbt (cleans, builds the star schema) -> data/marts/*.parquet
  -> Power Query (one query per table, path in the DataFolder parameter) -> Power BI model -> DAX measures -> visuals
```

**Star schema:** fact tables hold the numbers, dimension tables describe the codes.

| Table | Kind | What it holds |
|---|---|---|
| `fact_trade_world` | fact | each country's trade with the whole world: reporter x product x flow x year, USD and kg, 2012-2025 (12,967 rows) |
| `fact_trade_bilateral` | fact | who sells to whom: reporter x partner x product x flow, 2023 only (13,368 rows) |
| `dim_country` | dimension | 269 countries: name, short display label, ISO code (map), EU flag |
| `dim_partner` | dimension | same countries, used for the **destination** (a Reference of `dim_country`; Power BI allows one active link per table pair) |
| `dim_commodity` | dimension | 10 olive-oil product lines (extra virgin, virgin, refined, pomace...) plus "not split by grade" lines |
| `dim_flow` | dimension | export (FOB) / import (CIF) |
| `dim_year` | dimension | 2012-2025, 2025 flagged incomplete (`2025*`) |
| `check_bilateral_totals` | QA | proves "World" total = sum of partners for 509 country totals (max gap $0.009) |
| `_Measures` | holder | empty table that stores the DAX measures (89 in the final file) |

9 relationships on pages 1 and 2 (11 with `fact_balance` and `dim_crop_year`, section 7), all one-to-many, single direction, from each fact to each dimension (`dim_partner` only to the bilateral fact).

**Power Query work to point at (brief 7.1, 7.6):**

| Brief item | Where | Steps |
|---|---|---|
| Remove duplicates | `fact_trade_bilateral` | `DropWorldPartnerRows` ("World" rows are totals, keeping them doubles everything; proven by `check_bilateral_totals`), `DropSelfTradeRows` |
| Missing values | `fact_trade_world`, `stg_bilateral_all_rows`, `dim_commodity`, `dim_country` | `ZeroWeightToNull`, `MissingStatusWeightToNull` (a missing weight stays empty, never 0), `AssertEveryRowHasValue`, `NullVintagesToLabel`, `EmptyIso3ToNull` |
| Custom columns | dims, QA table | `display_label`, `is_eu`, `is_incomplete`, `year_label`, `valuation_basis`, `commodity_label`, `difference_usd`, `is_consistent` |
| Mapping / labels | `dim_country` | `LabelOverrides` (code 490 = Taiwan, 14 shorter names) with fallback to the official name |
| Date table | `dim_year` | built in M, with `is_incomplete` |
| Merge / reference | `dim_partner`, `check_bilateral_totals` | Reference query; merge of reporter names |
| Parameter | `DataFolder` | one path drives every Parquet read |

---

## 3. The DAX measures of page 1 (34), in plain words

**Key idea: filter context.** A measure is recalculated for every cell of a visual: on the "Spain, 2023" bar it only sees Spain
2023. That is why ratios are never stored in a column. The page always filters **olive oil (1509)** and **exports (X)**.

### 3.1 Base measures
| Measure | Meaning |
|---|---|
| `Value USD` | sum of dollars traded; everything else builds on it |
| `Weight kg` | sum of kilos, only where a weight is reported (missing weight adds nothing, not 0) |
| `Weight kt` | the same in thousand tonnes |
| `Value with weight USD` | dollars of the rows that also have a weight (needed for a price) |
| `Reporters reporting` | how many countries reported trade (98 in 2025 vs 116 in 2024) |

### 3.2 Data-quality class (decision D9): can we trust a country's weight?
Each **country x year** gets a grade:
- **reported:** at least 99% of its value has a weight and almost nothing is "not split by grade";
- **estimated:** weight exists, but one line carrying more than 10% of the value was estimated by the UN;
- **missing:** too much value without weight, so it is not used for prices;
- **no data:** nothing reported.

| Measure | Meaning |
|---|---|
| `_Class key` (hidden) | the grade of one country-year; internal helper |
| `Weight class` | shows the grade in a table (countries x years) |

### 3.3 Coverage
| Measure | Meaning |
|---|---|
| `Value reported USD`, `Value estimated USD`, `Value missing weight USD` | dollars of countries in each grade |
| `Coverage reported %`, `Coverage estimated %`, `Coverage missing %` | the same as shares; always add up to 100%; tell the viewer how far to trust the price |

The whole country goes into one grade (Tunisia 2023 is 100% "missing" even though 36% of its value had a weight): a strict, deliberate rule.

### 3.4 Price and volume
| Measure | Meaning |
|---|---|
| `World unit value` | **dollars / kilos**, only over "reported" and "estimated" countries; "missing" ones are left out of both top and bottom. Never summed, always recomputed |
| `World unit value (complete years)` / `(incomplete year)` | the same split in two series: the line (2012-2024) and the lone grey 2025 dot |
| `Implied volume kg` / `kt` | **total dollars / world price**: an **estimate** of the volume that does not dip when a big exporter reports no weight |
| `Column colour (grey if year incomplete)` | returns a colour code: olive, or grey for 2025 |

Example 2023: plain sum of weights 1,684 kt (too low: some countries have no weight); implied volume 1,824 kt.

### 3.5 Growth and averages
| Measure | Meaning |
|---|---|
| `Value YoY % (like-for-like)` | growth vs previous year, **only countries present in both years** (2025: -19.2% instead of a fake -28.0%) |
| `Value YoY % (all reporters)` | naive growth, kept to show the difference |
| `Reporters in both years` | how many countries the like-for-like growth uses (107 in 2023) |
| `Value 3y avg` | average of this year and the two before (smooths harvest swings) |

### 3.6 Shares and ranks
| Measure | Meaning |
|---|---|
| `Share of world exports` | country value / world value; `ALL(dim_country)` keeps the true world total even when a chart shows only the top 10 |
| `Top 10 exporters share` | combined share of the 10 biggest (96.4% in 2023): market concentration |
| `Exporter rank` | 1 = biggest exporter |
| `Incomplete year footnote` | writes the 2025 warning sentence from the data |

### 3.7 Bilateral (2023)
| Measure | Meaning |
|---|---|
| `Bilateral value USD`, `Bilateral weight kg` | value / kilos from one country to another |
| `Bilateral flow rank` | ranks exporter -> destination pairs (used for the top 20) |
| `Bilateral vs world total` | self-check: about **100%**; 200% would mean "World" rows were not removed |

### 3.8 QA
| Measure | Meaning |
|---|---|
| `QA rows checked` | 509 country totals checked |
| `QA rows out of tolerance` | 0 = every "World" total equals the sum of its partners |
| `QA max abs difference USD` | $0.009: rounding only |

---

## 4. Page 1 visuals: what each one shows and what to say

The page answers, top to bottom: **how much, at what price, who sells to whom.**
Page filters: `heading = 1509`, `flow_code = X`. Layout 1920 x 1080.

| # | Visual | Shows (2023) | What to say |
|---|---|---|---|
| T | Title + subtitle | scope line | olive oil 1509, exports FOB, nominal USD, UN Comtrade |
| S | Year slicer (tiles) | one year selected | drives the 4 cards and the top 10; trends and 2023 views ignore it on purpose (a trend must show all years) |
| Q | Check card | **100.0%** | bilateral total = world total: no double counting |
| C1 | Card: world exports | **$11.9bn** | total olive oil exports that year (2024: $15.3bn) |
| C2 | Card: growth | **+22.0%** | like-for-like; hover shows the naive +22.3% and 107 countries compared. 2025: -19.2% vs naive -28.0% |
| C3 | Card: unit value | **$6.51/kg** | average price from trustworthy countries only (2024: $8.52) |
| C4 | Card: coverage | **66.2% / 21.8% / 12.0%** | share of value with reported / estimated / missing weight: how much to trust C3 and V1 |
| V1 | Columns + line, 2012-2025 | bars = USD, gold line = implied volume (kt), 2025 grey | **value rose ($9.7bn to $15.3bn, 2022-2024) while estimated volume fell 20.5%: a price effect.** 2020 volume peak = low price that year ($3.08/kg) |
| V2 | Line, 2012-2025 | unit value, lone grey dot for 2025 | stable about $4/kg for ten years, then the drought spike: $6.51 (2023), $8.52 (2024); 2025 ($6.28) provisional, not joined |
| V3 | Bar chart, top 10 | Spain 36.6%, Italy 18.6%, Greece 10.6%, Tunisia 10.2%, Portugal 9.9% | concentrated market: top 10 = 96%; follows the slicer (Spain 41% in 2024) |
| V4 | Treemap, 2023 top 15 | box size = export value; Spain $4.34bn, Italy $2.21bn | same story visually; Spain is almost Italy + Greece + Tunisia. (The filled map is retired in this Power BI release, so the planned treemap fallback is used) |
| V5 | Table, top 20 flows 2023 | Spain to Italy $970M, Greece to Italy $822M, Italy to USA $720M, Spain to USA $683M | **the value chain:** Italy buys bulk from Spain and Greece, bottles and re-exports (e.g. to the USA). Reported by the exporter; World and self-trade rows removed |
| F | Footnote | "2025 is incomplete: 98 reporters so far against 116 in 2024..." | generated by a measure, updates by itself |

**2025 is handled the same way everywhere:** grey bar (V1), lone grey dot (V2), `2025*` label, footnote, like-for-like growth.

---

## 5. Likely questions and answers

1. **Why does value rise but volume not?** Prices rose (drought, smaller harvests), not quantities (V1 + V2).
2. **Why not add up prices?** A price is a ratio: always total dollars / total kilos, recomputed per selection.
3. **Why exclude some countries from the price?** Their weight is incomplete; including them would make oil look artificially expensive. C4 shows how much is excluded.
4. **What is implied volume?** An estimate (value / world price) that fills gaps where weight is missing; labelled as such.
5. **Why like-for-like growth?** 2025 is not finished; comparing different sets of countries would show a fake drop.
6. **How do you know the numbers are right?** Check card 100%, QA table (0 of 509 out of tolerance), and every visual was compared with values computed independently in SQL (`expected_values.md`).
7. **Why exports only?** Each trade appears twice (export and import) and at different valuations (FOB vs CIF).
8. **Why is the class (D9) a measure and not a column?** It is recomputed for whatever country and year is on screen, so it can never go stale and needs no extra table.
9. **Why two country tables?** The bilateral fact needs both the exporter and the destination; Power BI allows one active relationship per pair of tables, so `dim_partner` is a Reference copy of `dim_country`.

---

## 6. Page 2 (M4): "Where the money is captured"

### 6.0 What the page compares (say this first)

The page compares **three sellers (exporters)**, chosen for their **role in the value chain**, not for their size:

| Country | Role | Why it is on the page |
|---|---|---|
| Tunisia | bulk origin | sells oil mostly in bulk, cheaply |
| Italy | bottling hub | buys bulk oil, bottles it and re-exports it |
| Spain | producer and hub | largest producer, also bottles and re-exports |

Question: **does Tunisian oil sell for less than Italian and Spanish oil, and by how much?**
Most visuals compare the three **export prices**. One visual (B1) uses **buyers** as proof: six countries that buy from all three
sellers, and what each paid per kg for the same grade in the same year. In short: page 2 compares sellers, and uses buyers to show the gap is real.

### 6.1 The finding (D8, D24)

- **Question:** does Tunisian (bulk-origin) oil sell for less than Italian and Spanish oil, and is it a "large multiple"?
- **Answer:** **no multiple, but a persistent discount.** Italy's export price is **1.3 to 2.0 times** Tunisia's (2012-2022), never 2 or
  more. Tunisian oil sells at a **22 to 49% discount** (2012-2022); in the 2023 price spike it was at the low end (**23%**, estimate).
- **At the same border, same grade** (extra virgin, 2023): the USA paid **$5.71/kg** for Tunisian oil vs **$6.96** for Italian:
  **18% cheaper**. Same picture in Brazil, New Zealand, Switzerland, Spain; Canada is the exception (Tunisian slightly dearer).
- **Where Tunisian oil goes (2023):** **69% to EU Mediterranean** countries (mainly Italy and Spain, which bottle and re-export)
  and **23% to North America**.
- **Always say: "border price gap, not margin".** Trade data shows prices at the border, not profits; a gap is not proof of who captures the value.

### 6.2 The honest-data rules behind it (be ready to defend)

| Rule | Why | Effect |
|---|---|---|
| Price comparisons use **reported weights only** (D19) | a UN-*estimated* weight is computed from an assumed price, so using it to compare prices is circular | Tunisia **2024** is left out (its weight is estimated); Spain has gaps (2012, 2014, 2016-17, 2019, 2025) |
| **Tunisia 2023 = mirror estimate** (D13, D24) | Tunisia reported weight for only 36% of its 2023 export value | price = what importers paid for Tunisian oil, reported weights only: **$5.95/kg** (870M USD / 146 kt); shown as a separate marker, labelled |
| **Tunisia vs Italy and Spain only** | Greece and Portugal are mostly class "estimated": their lines would be broken | the comparison is clean every year it exists |
| **D8 test fixed before seeing the data** | avoids choosing the answer after the fact | "large multiple" needed 2 or more in some year; the highest is 1.98 (2020): framing dropped |

### 6.3 Power Query work added (brief 7.1)

| Step in `dim_country` | What it does |
|---|---|
| `RegionMap`, `MergeRegion`, `AddRegion` | custom regions (EU Mediterranean, Other EU, Other Europe, North Africa, Middle East, North America, Latin America, Asia-Pacific, Rest of world) from a code list, fallback "Other EU" / "Rest of world"; chosen over UN M49 because it follows the olive-oil story |
| `AssertRegionCodesExist` | guard: a mistyped code stops the refresh instead of silently falling into "Rest of world" |
| `AddTradeRole`, `AddIsBulkOrigin` | Bulk origin = Tunisia, Türkiye, Morocco; Bottling hub = Italy; Producer and hub = Spain (most of its exports are its own oil) |

`dim_partner` picks up the new columns automatically (it is a Reference of `dim_country`).

### 6.4 The page-2 measures (17, folder "9 Page 2"), in plain words

| Measure | Meaning |
|---|---|
| `Mirror unit value` | what importers paid per kg for oil **from** the country in view (their own import reports, reported weights only); 2023 only |
| `Export unit value (D8)` | the exporter's own price when its weight class is "reported"; otherwise the mirror estimate where it exists; otherwise blank |
| `Export unit value source` | says where the price came from: "reported by the exporter", "estimate: what importers paid (mirror)", "left out: UN-estimated weight (D19)", "no usable weight" |
| `Tunisia export price`, `Italy export price`, `Spain export price` | the D8 price for each country (fixed country, any year) |
| `Tunisia price source` | the source text for Tunisia (card tooltip) |
| `Tunisia export price (reported)` / `(estimate)` | two series so the chart draws the reported line and the 2023 estimate as a separate marker |
| `Tunisia discount vs Italy` / `vs Spain` | **1 - Tunisia / hub**: how much cheaper Tunisian oil is (the "origin price discount" of D8) |
| `Italy / Tunisia price ratio`, `Spain / Tunisia price ratio` | how many times the Tunisian price (the D8 test) |
| `Parity (1.0)` | the dashed "same price" reference line |
| `Import unit value (reported weights)` | what ONE importer paid per kg, by origin, from its own report: the same-border comparison |
| `Same-border discount vs Italy` | 1 - Tunisian / Italian price at the same importer |
| `Share of exporter's exports` | share of Tunisia's exports going to each destination region |

Key DAX idea to say: the hub prices use `CALCULATE` with `REMOVEFILTERS(dim_country)` and a fixed country code, so the three
prices sit side by side in one chart; the mirror measure **switches the roles** (`TREATAS` moves the country in view onto
`dim_partner`) and reads the importers' side.

### 6.5 Page 2 visuals: what each one shows and what to say

Page filter: `heading = 1509`. The year slicer drives the four cards and the trade-role chart only.

| # | Visual | Shows (2023) | What to say |
|---|---|---|---|
| T | Title | "Where the money is captured: the origin price gap" | Tunisia (bulk origin) vs Italy (bottling hub) and Spain (producer and hub) |
| K0 | Card, top right | **18.0%** | same border (USA), same grade (extra virgin): Tunisian oil 18% cheaper than Italian |
| S | Year slicer | 2023 | drives K1-K4 and B3 |
| K1 | Tunisia export price | **$5.95** (estimate) | 2022: $3.85; 2024: blank (UN-estimated weight, left out); hover for the source |
| K2 | Italy export price | **$7.77** | 2022: $5.36; 2024: $10.60 |
| K3 | Spain export price | **$6.57** | 2022: $4.04; 2024: $8.29 |
| K4 | Tunisia discount vs Italy | **23.4%** | 2022: 28.2%; 2020: 49.5% (the widest) |
| P1 | Line chart 2012-2025 | Tunisia (brown) always lowest; Italy (olive) highest; Spain (gold) in between, close to Tunisia | the order never changes; all three jump in 2023-2024 (drought); the light-brown dot is the 2023 estimate |
| P2 | Ratio chart | Italy/Tunisia 1.28-1.98, Spain/Tunisia 1.05-1.31, dashed line at 1.0 | **a discount, not a multiple**: never reaches 2; Spain sells close to Tunisia's price (both are big producers), Italy sells higher |
| B1 | Same border, same grade (bars) | per importer: Italy / Spain / Tunisia price per kg, extra virgin 2023 | the strongest evidence: same market, same grade, Tunisian oil cheaper almost everywhere (Canada is the exception) |
| B2 | Where Tunisian oil goes (bars) | EU Mediterranean $838M (69%), North America $279M (23%) | Tunisia sells mostly in bulk to the EU hubs, which re-export: links to page 1's flows (Spain to Italy, Italy to USA) |
| B3 | Price by trade role (columns) | Bulk origin $4.88, Producer and hub $6.57, Bottling hub $7.77 | the same ladder at group level (page-1 rule, D19). In 2023 "bulk origin" is Türkiye and Morocco only (Tunisia has no usable own weight) |
| F | Footnote | | border price gap, not margin; reported weights only; Tunisia 2023 estimate; Tunisia 2024 left out |

### 6.6 Which years each visual covers

| Visual | Years | Why |
|---|---|---|
| P1 price lines | 2012-2025 | each country's trade with the World, available every year |
| P2 ratio chart | 2012-2023 | 2024-2025 blank: Tunisia has no usable price there |
| K1-K4 cards, B3 trade role | any year (slicer) | e.g. 2015: Tunisia 3.29, Italy 4.98, Spain 3.88, discount 33.9% |
| K0 USA card, B1 same border, B2 regions | **2023 only** | they use the bilateral data, pulled for 2023 only (D1) |

Gaps: Tunisia 2023 has a price only thanks to the mirror estimate (needs bilateral data, so 2023 only); Tunisia 2024 is left out
(UN-estimated weight); Tunisia 2025 is not reported yet; Spain has gaps where its weights are not "reported".
Extending B1/B2 to other years would need bilateral pulls for more years (a pipeline change, about half a day).

### 6.7 Likely questions on page 2

1. **"So Italy captures the value?"** Not provable from trade data: we see a **border price gap**, not margins. Italy's higher
   price can also reflect bottling, branding, grade mix and transport. That is why the page says "not margin".
2. **"Is it the grade mix?"** B1 compares the **same grade** (extra virgin) at the **same border**: the gap is still there (USA 18%).
3. **"Why is 2024 missing for Tunisia?"** Its 2024 weights are UN estimates, which are computed from an assumed price: using them to
   compare prices would be circular. Rule fixed in D19, before page 2 was built.
4. **"Why trust the 2023 estimate?"** It is what 63+ importers reported paying, on their own reported weights (93% of the mirror
   weight), and it matches D13 (5.95). It is shown as a separate, labelled marker.
5. **"Why drop the 'large multiple' story?"** We fixed the test before looking (D8): a multiple needed 2 or more; the data peaks at 1.98.
   Reporting the discount honestly is stronger than forcing the headline.
6. **"Why these six importers?"** They are the largest buyers of Tunisian extra virgin oil that report weights for both Tunisian
   and Italian oil; a fair price comparison needs both. France, Portugal and Saudi Arabia were left out because their Tunisian weight is estimated.
7. **"Why only 2023 for the same-border chart?"** The bilateral (who-sells-to-whom) data was pulled for 2023 only (D1); the price
   trend itself covers 2012-2025.

---

## 7. Page 3 (M5): "Tunisia: harvest swings and who buys the oil"

### 7.1 The story in one minute

- **Pages 1 and 2 show what is traded; page 3 adds what is produced** (International Olive Council, IOC).
- **The harvest swings a lot:** from 70 to 440 thousand tonnes (kt) between 2012/13 and 2024/25. Average **225.5 kt**, standard
  deviation **109.7 kt**, so a typical swing is about **half the average harvest**. Direction flips in 9 of 11 chances. This pattern
  fits alternate bearing of olive trees; the data does not prove the cause.
- **Few buyers (2023):** Spain $483M (40%), Italy $302M (25%), USA $221M (18%): **83% together**.
- **More kilos than dollars:** in every usable year (2012-2023) Tunisia's share of world export kilos is above its share of dollars
  (2022: 9.2% of kilos, 8.3% of dollars). 2023 is an estimate; 2024 and 2025 have no kilos. Same direction as page 2's discount.
- **The records do not agree:** in 2023 Tunisia reports $1,207.6M of exports, 76 importers report $954.7M: **-20.9%**. Imports (CIF)
  should normally be higher, so freight does not explain the gap. We show it and do not claim a cause.
- **Independent check:** our Comtrade export volume, without intra-EU trade, is **3.7% below** the IOC figure.

### 7.2 The data (say it if asked)

| Question | Answer |
|---|---|
| Source | IOC `HO-W.xls` (Nov 2025 edition) and four IOC PDFs (2022 to 2025), saved unchanged in `data/raw/ioc` |
| Why PDFs if the table has everything? | they prove the figures are **revised**: Tunisia's 2022/23 harvest was 180, 180, then **217** kt; 2024/25 exports 310, then **275** |
| Grain of `fact_balance` | one row per country and crop year (500 rows, newest version only) |
| `dim_crop_year` | 1 October to 30 September. **Not linked to the calendar year table**: a harvest year crosses two calendar years |
| Two traps avoided | the EU row and its members must not be added (2023/24: 4,096 kt summed against the real 2,589); IOC EU trade is extra-EU only |
| Did the crop year boundary move to September? | **No evidence for olive oil.** All 12 IOC tables (2020/21-2025/26) say 1 October to 30 September. September is the start for table olives |

### 7.3 Power Query work added

| Step in `fact_balance` | What it does |
|---|---|
| `MergeNameMap`, `AssertAllNamesMapped` | IOC names to country codes; an unknown name stops the refresh |
| `DropPdfResidual` | drops the PDFs' "Other countries" line, which HO-W gives in detail (would double count) |
| `NewestRankPerKey`, `KeepNewestVersion` | **the duplicate removal**: the same country and year published several times, keep the newest (812 country-year-file rows become 500, including 12 dropped residual rows) |
| `PivotIndicators`, kg columns | four columns: production, imports, exports, consumption; 1 kt = 1,000,000 kg |
| guards | unique grain, one World row per year, estimates flagged |

All 500 rows come from HO-W, which is the newest; the PDFs are the history that gets removed.

### 7.4 The measures to be able to explain (folder "10 Page 3")

| Measure | Meaning in one sentence |
|---|---|
| `Production kt`, `Exports kt`, ... | the IOC figure for the country in view; a total never adds World or EU to countries |
| `Tunisia harvest mean` | average of the 13 harvests 2012/13-2024/25 |
| `Tunisia harvest SD` | **volatility**: how far a harvest typically is from the average, in kt |
| `Tunisia harvest CV` | SD divided by the average: the swing as a share of a normal harvest (0.49) |
| `Tunisia gauge value` / `target` | the chosen harvest against the mean of the 10 before it (2023/24: 220 against 215.2) |
| `Mirror gap % 2023` | (what buyers report - what Tunisia reports) / what Tunisia reports |
| `Tunisia share of world export value` / `kilos` | Tunisia's part of the world's dollars, and of its kilos |
| `Tunisia kilos source` | says if the kilos are Tunisia's own, the 2023 estimate, or left out |
| `Reconciliation difference %` | our export volume against the IOC's, 2023 |

The rest of the folder are helpers (labels, colours, steps of the calculations).

### 7.5 The visuals

| Visual | Shows | What to say |
|---|---|---|
| Slicer | crop year | drives the gauge only, on purpose |
| 5 cards | 225.5; 109.7; 0.49; -20.9%; -3.7% | average, swing in kt, swing relative to the average, records gap, independent check |
| Harvest columns | 70 (2013/14) to 440 (2019/20), gold line = average | up and down almost every year |
| Gauge | 220 against 215.2 | a normal harvest; 2024/25 is 340 against 230.2. **Blank for 2025/26** (estimate), no target before 2022/23 |
| Matrix | production, imports, exports, consumption | 2024/25 provisional; 2025/26 grey, an IOC estimate |
| Share lines | dollars against kilos, 2012-2024 | kilos above dollars in each year that has both; kilos stop at 2023 |
| Buyers | top 10, 2023 | three buyers take 83% |

### 7.6 Likely questions on page 3

1. **"Why is the reconciliation only within 10%?"** The limit was fixed before computing. It compares a calendar year with two crop
   years (3/4 of 2022/23 plus 1/4 of 2023/24, assuming even monthly trade), uses the world unit value for trade outside the EU, and
   we do not know whether the IOC balances include pomace oil. Result: 1,033 against 1,073 kt.
2. **"Why remove intra-EU trade?"** IOC counts EU trade with outsiders only; Comtrade counts Spain to Italy too.
   Left in, our figure would be 70% above.
3. **"Why no 2024 kilos?"** Tunisia's 2024 weight is a UN estimate, computed from an assumed price: using it would be circular (D19).
4. **"Why does Tunisia report more than its buyers?"** Not provable here. Possible reasons: countries that did not report, shipments
   booked in another year, or another origin declared.
5. **"Is 13 harvests enough for a standard deviation?"** It is a small sample: it shows the size of the swings, not a forecast.
6. **"Why are the mirror gap and the buyers 2023 only?"** Who-sells-to-whom data was pulled for 2023 only (D1).

---

