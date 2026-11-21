# Build guide: Power BI v1, global page (M3)

You build the `.pbix` by hand in Power BI Desktop. Everything you paste is in this folder. The numbers to check against are in
`expected_values.md`. Decisions behind each choice: `DECISIONS.md` D7, D8, D9, D12, D14-D22.

```
powerbi/
  queries/    Power Query M, one file per query (paste into Advanced Editor)
  measures.dax  all DAX measures, with comments
  expected_values.md   numbers each visual must show (generated)
  reference/expected.sql, run_expected.py   how those numbers were computed (DuckDB, no DAX)
```

Do the steps in order; each ends with a check.

---

## 0. Before you start

1. Power BI Desktop, any 2024 or later release. Parquet is built in (Get Data > Parquet). No extra connector.
2. The marts exist: `data\marts\` has `fact_trade_world.parquet`, `fact_trade_bilateral.parquet`, `dim_country.parquet`,
   `dim_commodity.parquet`, `dim_flow.parquet`. If not, run `uv run python -m oliveoil.build` from the repo root.
3. Turn off automatic relationships (otherwise Power BI links `dim_country[code]` to `dim_partner[code]`, which is wrong):
   File > Options and settings > Options > **Current File** > Data Load > untick "Autodetect new relationships after data is loaded".
   (Create a new empty report first, then set this, then continue.)
4. Save the empty file right away as `C:\Users\benje\Iter\olive-oil-value-chain\powerbi\olive_oil_trade_v1.pbix`.
   `.gitignore` has `*.pbix`, so git never sees it (D10). Check once with `git status`: the file must not be listed.

---

## 1. Create the `DataFolder` parameter

The queries read the Parquet files through one text parameter, so the report refreshes on another machine by changing one value.

1. Home > **Transform data** (opens Power Query Editor).
2. Home > **Manage Parameters** > New Parameter.
3. Name: `DataFolder`. Type: `Text`. Suggested Values: `Any value`. Current Value:
   `C:\Users\benje\Iter\olive-oil-value-chain\data\marts\` (trailing backslash optional). OK.

(Alternative: paste the line in `queries/DataFolder.pq` into a blank query. Same result.)

---

## 2. Paste the queries (graded Power Query work)

For each row of the table, in the Power Query Editor: Home > New Source > **Blank Query** > right-click the query >
**Advanced Editor** > select all, delete, paste the whole file > Done. Then rename the query (F2 or Properties) to the name in the
table. Keep the **order**: later queries use earlier ones.

| # | File | Query name | Load? | Notes |
|---|---|---|---|---|
| 1 | `DataFolder.pq` | `DataFolder` | parameter | step 1 above |
| 2 | `dim_country.pq` | `dim_country` | yes | display_label, is_eu, Taiwan |
| 3 | `dim_partner.pq` | `dim_partner` | yes | **right-click `dim_country` > Reference**, rename the new query. Do not paste. |
| 4 | `dim_commodity.pq` | `dim_commodity` | yes | |
| 5 | `dim_flow.pq` | `dim_flow` | yes | |
| 6 | `dim_year.pq` | `dim_year` | yes | built in M, 2012-2025 |
| 7 | `fact_trade_world.pq` | `fact_trade_world` | yes | |
| 8 | `stg_bilateral_all_rows.pq` | `stg_bilateral_all_rows` | **no** | right-click > untick **Enable load** |
| 9 | `fact_trade_bilateral.pq` | `fact_trade_bilateral` | yes | the two named drop steps |
| 10 | `check_bilateral_totals.pq` | `check_bilateral_totals` | yes | QA table, no relationships |
| 11 | `_Measures.pq` | `_Measures` | yes | holds the DAX measures |

Checks in the Power Query Editor (select a query, look at the bottom-left status bar or the Applied Steps):

- `fact_trade_world`: 12,967 rows. `stg_bilateral_all_rows`: 14,708 rows. `fact_trade_bilateral`: 13,368 rows.
- In `fact_trade_bilateral` click the step `DropWorldPartnerRows` (13,386 rows left), then `DropSelfTradeRows` (13,368).
  18 self-trade rows go. The count before the first drop is 14,708, so 1,322 World rows go.
- `check_bilateral_totals`: 509 rows; column `is_consistent` is TRUE on every row; `abs_difference_usd` at most about 0.01.
- `dim_country`: 269 rows; row 490 shows `display_label` Taiwan, `iso3` TWN; `is_eu` is TRUE on 27 rows.
- `dim_partner`: same 269 rows. `dim_commodity`: 10. `dim_flow`: 2. `dim_year`: 14 (2025 `is_incomplete` TRUE).


**The 27 EU members used for `is_eu`** (Comtrade codes, each name checked against `dim_country.parquet`; current members, no UK; a static flag, not membership by year):
Austria 40, Belgium 56, Bulgaria 100, Croatia 191, Cyprus 196, Czechia 203, Denmark 208, Estonia 233, Finland 246, France 251,
Germany 276, Greece 300, Hungary 348, Ireland 372, Italy 380, Latvia 428, Lithuania 440, Luxembourg 442, Malta 470, Netherlands 528,
Poland 616, Portugal 620, Romania 642, Slovakia 703, Slovenia 705, Spain 724, Sweden 752.
Easy mistakes the check catches: France is 251 (250 is the ISO number), Italy 380 (not 381), Belgium 56 (58 is the old Belgium-Luxembourg).

**Display labels** (`LabelOverrides` step in `dim_country`): 490 Taiwan (Comtrade's "Other Asia, nes"), 842 United States, 410 South Korea,
643 Russia, 784 UAE, 344 Hong Kong, 275 Palestine, 214 Dominican Republic, 446 Macao, 498 Moldova, 834 Tanzania, 408 North Korea,
418 Laos, 180 DR Congo, 68 Bolivia. Every other country keeps the reference name (the other names among the ~40 largest olive-oil
traders are already short; the list is in `reference/expected.sql` too and must stay identical).

If a refresh fails with "value_usd is null", "duplicate rows" or "not all 27 EU codes": these are deliberate guards, they stop on bad
data instead of loading it. Read the message, check the marts, do not delete the step.

If you get `Formula.Firewall` / privacy-level errors: File > Options > **Current File** > Privacy > "Ignore the Privacy Levels...".
All sources are local files, so this is safe here.

Then Home > **Close & Apply**.

---

## 3. Model: columns, hiding, relationships

### 3.1 Column settings (Table view or Model view > Properties)

- `dim_year[year_label]`: Column tools > **Sort by column** > `year`. (So `2025*` sorts after `2024`.)
- `dim_commodity[grade_group]`: Sort by column > `grade_group_sort`.
- `dim_country[iso3]` and `dim_partner[iso3]`: Data category > **Country/Region**. Do the same for `dim_country[display_label]`.
- All numeric columns that are not meant to be summed (`reporter_code`, `partner_code`, `year`, `code`): Summarization > **Don't summarize**.
- `dim_year[year]`: Summarization > Don't summarize.

### 3.2 Hide what nobody should drag into a visual

Model view, select the column > Properties > Is hidden = Yes:

- `fact_trade_world`: all columns (use measures only). Same for `fact_trade_bilateral`.
- `dim_country[code]`, `dim_partner[code]`, `dim_commodity[commodity_code]`, `dim_flow[flow_code]` keep visible only if a slicer
  needs them. Page filters use `dim_flow[flow_code]` and `dim_commodity[heading]`: those two stay visible.
- `_Measures[placeholder]`: hide. The table now shows the calculator icon: that is the measure table.
- `check_bilateral_totals`: leave visible (it is the QA table).

### 3.3 Relationships

Model view > Home > **Manage relationships** > New. Each one is **Many to one (*:1)** from the fact column to the dimension key
(the same as one-to-many from the dimension), **Cross-filter direction: Single** (the dimension filters the fact), **Active: yes**.
Nine relationships:

| # | From (many) | To (one) | Cardinality | Direction | Active |
|---|---|---|---|---|---|
| 1 | `fact_trade_world[reporter_code]` | `dim_country[code]` | many to one | single | yes |
| 2 | `fact_trade_world[commodity_code]` | `dim_commodity[commodity_code]` | many to one | single | yes |
| 3 | `fact_trade_world[flow_code]` | `dim_flow[flow_code]` | many to one | single | yes |
| 4 | `fact_trade_world[year]` | `dim_year[year]` | many to one | single | yes |
| 5 | `fact_trade_bilateral[reporter_code]` | `dim_country[code]` | many to one | single | yes |
| 6 | `fact_trade_bilateral[partner_code]` | `dim_partner[code]` | many to one | single | yes |
| 7 | `fact_trade_bilateral[commodity_code]` | `dim_commodity[commodity_code]` | many to one | single | yes |
| 8 | `fact_trade_bilateral[flow_code]` | `dim_flow[flow_code]` | many to one | single | yes |
| 9 | `fact_trade_bilateral[year]` | `dim_year[year]` | many to one | single | yes |

**Nothing** connects `dim_country` and `dim_partner` (they are two separate tables on purpose), and `check_bilateral_totals` and
`_Measures` stay unconnected. If Power BI shows any other relationship line, delete it.

The model is a star with two facts (D15): `dim_country`, `dim_commodity`, `dim_flow`, `dim_year` are shared; `dim_partner` is the
role-playing copy for the destination (D21). `fact_trade_bilateral` has only 2023, so any visual that needs other years uses the
world fact.

Check: Model view shows two stars sharing four dimensions, `dim_partner` attached to the bilateral fact only.

---

## 4. Measures

1. Model view or Data view > select table `_Measures`.
2. Open `measures.dax`. For each measure: Home > **New measure**, paste one block (from the measure name to the end of its formula),
   Enter. Comment lines are optional. `_Class key` is internal: after creating it, right-click > **Hide**.
3. Formats (Measure tools > Format): value measures: Currency or Whole number, and set Display units (Millions or Billions) on the visual.
   Percent measures: Percentage, 1 decimal. `World unit value`: Decimal number, 2 decimals. `Weight kt`, `Implied volume kt`: Whole number.

Create them in the file order. The first paste may be slow; Power BI parses each as you go. Errors on a measure usually mean a
table or column name differs from `queries/*.pq`: names are case-sensitive in the guide, not in DAX.

Quick check before drawing anything: create a Card with `Value USD` and nothing else. With no filter it shows the sum of both
flows, both headings and all years. That is fine, the page filters come next.

---

## 5. Page 1: layout (D20)

Page canvas: View > Page view > Fit; Format page > Canvas settings > Type `16:9` (1280 x 720). Page name: `1 Global picture`.
Colours (Format > theme, or set per visual): olive `#4C6B3A`, gold `#C9A227`, brown `#8C4A2F`, grey for incomplete `#BDBDBD`,
text `#333333`. Font Segoe UI.

### 5.1 Page filters (do this first)

Filters pane > "Filters on this page", drag in and select (Basic filtering):

- `dim_commodity[heading]` = **1509** (olive oil; D12, D20). The "1509R not split by grade" line is included because it belongs to
  heading 1509.
- `dim_flow[flow_code]` = **X** (exports, FOB; D20).

Every visual below is already limited to these two filters.

### 5.2 Visuals

Positions are suggestions (x, y, width, height in pixels at 1280 x 720). Turn on "Edit interactions" (Format > Edit interactions)
as stated.

| # | Visual | Position | Content |
|---|---|---|---|
| T | Text box | 24, 10, 860 x 44 | Title: **Global olive oil trade: how much, and at what price** (20 pt bold). Subtitle line (11 pt grey): *HS 1509 olive oil, exports (FOB), nominal USD. Source: UN Comtrade.* |
| S | Slicer | 24, 58, 1232 x 38 | see below |
| C1 | Card | 24, 104, 300 x 88 | see below |
| C2 | Card | 332, 104, 300 x 88 | see below |
| C3 | Card | 640, 104, 300 x 88 | see below |
| C4 | Multi-row card | 948, 104, 308 x 88 | see below |
| V1 | Line and clustered column | 24, 200, 620 x 250 | see below |
| V2 | Line chart | 652, 200, 604 x 250 | see below |
| V3 | Clustered bar | 24, 458, 300 x 226 | see below |
| V4 | Filled map | 332, 458, 400 x 226 | see below |
| V5 | Table | 740, 458, 516 x 226 | see below |
| Q | Card | 900, 10, 356 x 44 | see below |
| F | Card | 24, 688, 1232 x 28 | footnote |

**S. Year slicer.** Field `dim_year[year_label]`. Format > Slicer settings > Style **Tile**; Selection > **Single select** on,
"Select all" off. Click **2023** (or 2024) and keep it selected when you save. Edit interactions: the slicer filters C1, C2, C3, C4 and
V3 only. Select the slicer, then for V1, V2, V4, V5 and Q click the "none" icon (circle with a slash).

**C1. World export value.** Field `[Value USD]`. Title "World exports, selected year". Format: Callout value > Display units
**Billions**, 1 decimal. Expected 2023: 11.9bn; 2024: 15.3bn.

**C2. Growth like-for-like.** Field `[Value YoY % (like-for-like)]`. Title "Growth vs previous year (reporters present in both years)".
Add to Tooltips (Visualizations > Tooltips well): `[Value YoY % (all reporters)]`, `[Reporters in both years]`. Format percentage, 1 decimal.
Expected 2023: +22.0%; 2024: +29.6%; 2025: -19.2% (plain -28.0%).

**C3. World unit value.** Field `[World unit value]`. Title "World unit value, USD per kg". 2 decimals. Expected 2023: 6.51; 2024: 8.52.
Sub-title (Format > Title > Subtitle on): "Only reporters with usable weight (see coverage)".

**C4. Coverage card (D19).** Visual **Multi-row card**, fields `[Coverage reported %]`, `[Coverage estimated %]`,
`[Coverage missing %]` (rename in the field well: "Weight reported", "Weight estimated", "Weight missing"). Title "Share of export
value by weight class, selected year". Percentage, 1 decimal. Expected 2023: 66.2% / 21.8% / 12.0%.

**V1. World exports, value and implied volume 2012-2025.** Visual *Line and clustered column chart*.
- X-axis `dim_year[year_label]`. Column y-axis `[Value USD]`. Line y-axis `[Implied volume kt]`.
- Format: Columns > Colors > **fx** > Format style *Field value* > What field `[Column colour (grey if year incomplete)]`. (Gives 2025
  grey.) Line colour gold, markers on. Secondary axis title "implied volume (estimate), thousand tonnes", primary "USD" with display units Billions.
- Title "World exports: value (columns) and implied volume, estimate (line)". Subtitle (Format > Title > Subtitle on): "Implied volume
  = world export value / world unit value; an estimate".
- Tooltips: add `[Coverage missing %]` and the plain `[Weight kg]` (rename it "Plain sum of reported weights, kg"), so the viewer sees how much
  value has no weight that year and how far the plain sum is from the estimate.
- The line is an estimate, not the plain sum of weights: it is the whole world export value divided by the world unit value, which is
  built only from reporters with usable weight (D19), so it does not dip when a big exporter has no weight. Caption under the chart:
  "Implied volume = world export value / world unit value (reporters with usable weight). An estimate."

**V2. World unit value 2012-2025.** Visual *Line chart*. X-axis `dim_year[year_label]`. Values: `[World unit value (complete years)]`
and `[World unit value (incomplete year)]`. Format: complete series olive, line 2.5 px, markers on; the incomplete series: Lines >
line width 0 (or transparency 100%) and Markers size 9, colour grey `#BDBDBD`. Title "World unit value, USD per kg
(reporters with usable weight)". Tooltips: `[Coverage reported %]`, `[Coverage estimated %]`, `[Coverage missing %]`.

**V3. Top 10 exporters.** Visual *Clustered bar chart*. Y-axis `dim_country[display_label]`, X-axis `[Share of world exports]`.
Filters on this visual: `display_label` > Filter type **Top N** > Show items Top **10** > By value `[Value USD]` > Apply filter.
Sort by `[Share of world exports]` descending. Data labels on, 1 decimal percentage. Title "Top 10 exporters, share of world exports
(selected year)". Expected 2023: Spain 36.6%, Italy 18.6%, Greece 10.6%, Tunisia 10.2%, Portugal 9.9%, Turkiye 6.2%, Argentina 1.8%,
Chile 1.0%, France 1.0%, United States 0.5%. Add the card number `[Top 10 exporters share]` (96.4% in 2023) in the subtitle or a small
card next to the title: the top 10 hold about 96% every year, so the ranking, not the total, is the information.

**V4. Map.** Visual *Filled map*. Location `dim_country[iso3]` (data category Country/Region). Colour saturation `[Value USD]`
(Format > Colors: min white, max olive). Tooltips: `dim_country[display_label]`, `[Share of world exports]`. Filters on this visual:
`dim_year[year]` = **2023**. Title "Export value by country, 2023".
- If a country does not colour (Taiwan, Turkiye), put `dim_country[display_label]` in Location instead of `iso3`.
- **If the map visual is disabled** (File > Options > Security > "Use Map and Filled Map visuals" is unticked, or blocked by the
  organisation, or the visual shows a "can't display" message): do not try to unblock it. Replace V4 by a *Treemap* (Category
  `dim_country[display_label]`, Values `[Value USD]`, same 2023 visual filter, Top N 15 by `[Value USD]`) and keep V5 as the page
  carrier. D20 requires the top-20 flows visual for this reason. No custom visuals.

**V5. Top 20 flows.** Visual *Table*. Columns: `dim_country[display_label]` renamed "Exporter", `dim_partner[display_label]` renamed
"Destination", `[Bilateral value USD]` renamed "Value 2023". Filters on this visual: add the measure `[Bilateral flow rank]`, Filter
type Advanced > "is less than or equal to" **20** > Apply. Sort by Value 2023 descending. Format > Cell elements > Data bars on
the value column; Totals off. Title "Top 20 export flows, 2023 (as reported by the exporter; World and self-trade rows removed)".
Expected top rows: Spain > Italy 969.8M, Greece > Italy 822.4M, Italy > United States 719.8M, Spain > United States 683.2M,
Portugal > Spain 570.5M ... the 20 flows together 7,772.8M = 65.5% of all bilateral exports.
If the table shows more than 20 rows there is a tie at rank 20: acceptable.

**Q. Bilateral total check.** Card `[Bilateral vs world total]`, title "Check: bilateral total vs world total, 2023". Expected **100.0%**.
If it shows about 200%, the Power Query step `DropWorldPartnerRows` is missing or wrong (D15, D17).

**F. Footnote.** Card with `[Incomplete year footnote]` (turn Category label off, font 10 grey). Reads: "* 2025 is incomplete: 98 reporters
so far against 116 in 2024. Greyed out. Growth into 2025 compares only reporters present in both years."

### 5.3 The incomplete year (2025), checklist

- V1 column for 2025 is grey (field-value colour rule).
- V2 point for 2025 is a lone grey marker.
- The axis label reads `2025*`.
- Footnote F is on the page.
- C2 shows the like-for-like growth (not the plain one) when 2025 is selected.

---

## 6. Verify against the expected values

Open `expected_values.md` next to Power BI. For each, pick the year in slicer S and read the card; hover over chart points.

| Check | 2015 | 2023 | 2024 | 2025 |
|---|---|---|---|---|
| World export value (C1), M USD | 7,311.3 | 11,875.5 | 15,294.9 | 11,012.7 |
| Implied volume, kt (V1 line, `[Implied volume kt]`) | 1,819.7 | 1,824.5 | 1,795.6 | 1,754.5 |
| Plain weight sum, kt (V1 tooltip, `[Weight kg]` / 1e6) | 1,819.6 | 1,684.5 | 1,780.0 | 1,925.0 |
| World unit value (C3), USD/kg | 4.02 | 6.51 | 8.52 | 6.28 |
| Coverage reported / estimated / missing (C4) | 91.4 / 8.6 / 0.0 | 66.2 / 21.8 / 12.0 | 76.5 / 22.1 / 1.4 | 39.2 / 12.6 / 48.3 |
| YoY like-for-like (C2) | +4.0% | +22.0% | +29.6% | -19.2% |
| YoY plain, in the C2 tooltip | +4.0% | +22.3% | +28.8% | -28.0% |

Also: Top 10 share 2023 96.4% (V3); Q = 100.0%; V5 first row Spain > Italy 969.8M; `check_bilateral_totals` table (QA rows
out of tolerance = 0, 509 rows checked, max difference about 0.01 USD).

Single-country test: click Tunisia in V3. V2 shows a unit value in every year except 2023 and 2025 (2023 class missing because only 36% of
its value has weight; 2025 no data) and 2024 is shown because its weights are estimated (class estimated, 9.98 USD/kg). C4 for
Tunisia 2023 shows 100% missing. Click Spain: unit value blank in 2012, 2014, 2019, 2025.

Optional diagnostic visual (delete before submitting): a *Matrix*, rows `dim_country[display_label]` (Top N 10), columns
`dim_year[year]`, values `[Weight class]`. Compare with the class table in `expected_values.md` ("D9 class of the five chart reporters").

If a number is off:
- Everything is 2x: partner = World drop missing (Q shows 200%).
- Cards show the sum of two flows: page filter flow = X is missing.
- Unit value blank everywhere: a relationship is missing, so `_Class key` sees no lines (check relationship 2, `dim_commodity`).
- Unit value correct for one year, blank in the total: expected, `[World unit value]` works with any year context, check the card has a year.
- `Value YoY %` blank: more than one year is in the context (no year slicer selection).

---

## 7. Save and submit

- Save (Ctrl+S). The `.pbix` is under `powerbi/` and ignored by git (`*.pbix` in `.gitignore`). If you prefer to keep it outside the repo,
  any folder works: only `DataFolder` must still point to the marts when you refresh.
- For submission, copy the `.pbix` and the five Parquet files (the "datasets used") together. The `.pbix` already contains the data, so
  it opens without them; they are only needed to refresh.
- Before sending: Transform data > Edit parameters shows the path. It does not matter on the examiner's machine unless they refresh.

---

## 8. What is graded here and what to say (brief 7.1, 7.2, 7.3, 7.6)

**Power Query (brief 7.1 and 7.6): the work is in these steps. Be ready to point at each.**

| Brief item | Where | Steps to show |
|---|---|---|
| Remove duplicates | `fact_trade_bilateral` | `DropWorldPartnerRows`: the partner = World rows are the sum of the partner rows, so keeping them doubles every total. `check_bilateral_totals` proves it first (509 reporter-flow-headings, difference below 0.01 USD). Then `DropSelfTradeRows` (18 rows, D18). Be exact: this is a structural duplicate removal. The `AssertGrainIsUnique` steps are guards (dbt already guarantees unique rows), they stop the refresh instead of removing anything. |
| Handle missing values | `fact_trade_world`, `stg_bilateral_all_rows`, `dim_commodity` | `ZeroWeightToNull`, `MissingStatusWeightToNull` (weight stays null, never 0, D9), `AssertEveryRowHasValue`, `NullVintagesToLabel`, `EmptyIso3ToNull`. Be exact: on today's data the two weight steps change nothing, dbt already delivers null; they are the safety net. |
| Custom columns | `dim_country`, `dim_year`, `dim_flow`, `dim_commodity`, `check_bilateral_totals` | `display_label`, `is_eu`, `is_incomplete`, `year_label`, `valuation_basis`, `commodity_label`, `grade_group_sort`, `difference_usd`, `is_consistent`. |
| Mapping tables / display labels | `dim_country` | `LabelOverrides` (Taiwan for code 490 and 14 shortened names), `MergeLabelOverrides`, `AddDisplayLabel` with fallback to the reference name. Region grouping is deferred to M4 (D21). |
| Date table | `dim_year` | List of years built in M, `is_incomplete`. |
| Merge / reference | `dim_partner`, `check_bilateral_totals`, `dim_country` | Reference query for the role-playing dimension; nested join of reporter names. |
| Parameter / refresh | `DataFolder` | One parameter drives six Parquet reads. |
| Layer boundary (D17) | all | dbt: keys, raw measures, weight status, remainder line, tests. Power Query: labels, flags, year table, World and self-trade drops. DAX: ratios and growth. |

**DAX (brief 7.2, 13).** Simple aggregate: `Value USD`, `Weight kg`. Non-additive ratio: `World unit value` (never summed, recomputed
per context; blank where the class is missing). Derived estimate: `Implied volume kg` (value / world unit value, the V1 line). Time intelligence: `Value YoY % (like-for-like)`, `Value 3y avg`. Share with filter-context
manipulation: `Share of world exports` (`ALL(dim_country)`). Data-quality measures: the weight class, `Coverage ... %`, `QA rows out of tolerance`,
`Bilateral vs world total`. Calculated columns: none, on purpose (every derived number depends on the filter context, so it is a measure).
Not yet covered: KPI with a target (gauge), rolling 12-month average (dropped by D14), volatility (needs IOC data, M5).

**One thing to say out loud:** the D9 class is a measure, not a column. It is recomputed for the reporter, year and flow in view, so it
cannot go stale and needs no extra table (D19). The cost is performance on large visuals; the page has about 1,700 reporter-year-flow keys, which is fine.
