# Project: Global Olive Oil Trade — Where the Value Is Captured

**Repo:** `olive-oil-value-chain`
**Deadline:** submission Mon 30 Nov 2026 (midnight, Classroom) · defense Tue 1 Dec & 8 Dec
**Course:** Power BI TP — Faculté des Sciences de Tunis

---

## 1. What this project is

A **storytelling Power BI dashboard** on the global olive oil trade, with Tunisia as a drill-down, backed by a
custom-built ETL pipeline.

**The central finding the dashboard must land:** Tunisia and other bulk-origin producers export olive oil cheaply
in bulk. Italy and Spain import it, bottle it, and re-export at a large multiple. The dashboard quantifies that
value-capture gap from trade statistics, against the 2023–24 global price spike and the 2025 collapse.

Settled scope: **global story, Tunisia as drill-down** (not Tunisia-only).

---

## 2. How we work — READ THIS FIRST

### 2.1 The loop

Every milestone runs through the same five steps. Do not skip steps, do not merge them.

1. **Decide together.** In chat, scoped to one milestone. Options, cost of each, recommendation with reasoning.
   Then **write the outcome into `DECISIONS.md`.** This is not optional — agent sessions start cold, and the
   decisions log is the only thing that survives between them. Without it, session four re-litigates what session
   two settled and reaches a different answer.
2. **Profile before transform.** For anything data-touching, look at the actual data before a model gets written.
   Most design assumptions die at this moment, cheaply.
3. **Implement.** One milestone. Respect the stop condition below.
4. **Review and test together.** See §2.3 for what "test" means here.
5. **Commit, with `DECISIONS.md` updated.**

### 2.2 The stop condition

During implementation, **stop and ask** on any decision that changes:
- the **grain** of a fact table
- a **layer boundary** (what happens in dbt vs Power Query vs DAX)
- the **data model** (new table, changed relationship, changed key)
- anything **hard to reverse**

Everything smaller: decide it, implement it, and log it in the session summary so it surfaces at review.

Examples of things that look small and are not: what to do when a Comtrade reporter returns nothing for a year
(skip / null-fill / fail loudly); whether unit value is computed in dbt or left for Power Query; the partitioning
of raw landing files.

### 2.3 What "test" means for this project

Not unit tests. Three things:
- `dbt test` — grain uniqueness and referential integrity on every model
- **One reconciliation check against an independent source:** does the computed world export total match IOC's
  published figure within a stated tolerance? This is the test that catches real modelling errors, and it is the
  single strongest thing to be able to state in the defense.
- Visual sanity check in Power BI — do the unit values have plausible magnitudes per country and year

### 2.4 Advisor posture

- Accuracy over agreement. No opening praise, no filler validation.
- Flaws, gaps and risky assumptions go in the first sentence.
- Tag confidence on key claims: `[Certain]` / `[Likely]` / `[Guessing]`. Say upfront if a reply is mostly guesswork.
- When I'm wrong: "I disagree because [reason]. Here's what I'd do instead: [alternative]. The risk in your
  approach is [downside]."
- Hold your position if I push back without new facts — unless the claim was tagged `[Guessing]`.
- No metric theater. Push back on weak design decisions.
- Don't delegate to subagents unless I ask.
- Always explain in a simple manner.
- After each big decision, write an implementation plan and get my approval before building.
- Before every session, decide with me what that session will do. Do not start work until the session's goal is agreed.

---

## 3. Sequencing principle

**Organize around independently-shippable states, not pipeline layers.**

The instinct is to build the pipeline properly and then put a dashboard on top. That is the trap: the pipeline holds
all the risk (PDF parsing, crop-year reconciliation, orchestration) and none of the grade.

Inverted: from ~18 Nov onward there must be a **submittable `.pbix` at all times**, with the pipeline growing
underneath it. If everything goes wrong on 28 Nov, submit the current state and lose nothing that is graded.

---

## 4. Graded vs not graded

### GRADED (the professor sees only this)
- The `.pbix` file
- The datasets used
- A short doc, **max 5 pages**

### NOT GRADED (skill-building; professor never sees it)
- The whole ETL / ingestion / orchestration layer
- dbt models, tests, lineage docs
- Raw landing zone, revision detection, source scrapers

**Hard rule:** the graded deliverable must never depend on the ungraded pipeline being finished.

**Known risk to manage deliberately:** the pipeline is more interesting than Power BI theme formatting. Spending
60% of the effort on the ungraded half can be a defensible CV choice — but make it knowingly, not by drift.

---

## 5. Milestones

| # | Milestone | Target | Notes |
|---|---|---|---|
| M1 | Comtrade extract + **weight null-rate profile per reporter-year** | 12–14 Nov | **Gate.** See §6 |
| M2 | Minimal star schema in dbt (Comtrade only) → Parquet | 14–17 Nov | |
| M3 | **`.pbix` v1 — global page only** | 17–18 Nov | **First shippable state** |
| M4 | Page 2 + the DAX carrying the value-capture finding | 19–21 Nov | Project now has its point |
| M5 | IOC PDFs → second fact table → Tunisia page | 22–25 Nov | Riskiest work, purely additive |
| M6 | Orchestration, dbt tests, lineage docs | 25–27 Nov | Pure CV layer. **Droppable** |
| M7 | 5-page doc + defense prep | 27–29 Nov | **Reserve this, don't squeeze it** |
| — | Submit on Classroom | **30 Nov, midnight** | |
| — | Defense | 1 Dec / 8 Dec | Where the grade is actually decided |

**Write the 5-page doc incrementally.** Every `DECISIONS.md` entry is a paragraph of it. Left to the end, you'll be
reconstructing your own reasoning from memory — and the reasoning is the most valuable content in that doc.

**Rehearse the defense.** The two strongest answers are the crop-year boundary decision (§8.2) and the Power Query
layer-boundary choices (§7.6).

---

## 6. M1 is a gate, not a task

The headline finding depends on `unit value = value ÷ net_weight_kg`. **Comtrade's weight coverage is patchy.**
`[Likely]`

Before any model is written: pull one year for the full reporter set and report **weight null-rate per
reporter-year**. If weight is missing for Tunisia, Italy or Spain across the relevant years, the value-capture story
is not buildable from Comtrade alone and needs a fallback — supplementary quantity, or IOC volumes joined at a
coarser grain.

This is a week-one discovery, not a week-three one. Do not proceed past M1 without it.

---

## 7. University requirements (from the professor's brief)

Assignment: "Conception d'un tableau de bord interactif avec Power BI." Everything below is assessed.

### 7.1 Data collection and preparation
- Import one or more files (Excel, CSV, database, etc.)
- Clean and transform **via Power Query**: remove duplicates, handle missing values, create custom columns
- Data modeling: describe the tables and relationships — **star schema**

### 7.2 DAX indicators and measures
- Measures (brief's examples: total sales, growth rate, monthly average)
- Calculated columns where needed
- The project's key KPIs

### 7.3 Dashboard design
- Appropriate visuals: bars, cards, matrices, gauges, lines
- Formatting: theme, colours, layout
- Filters and slicers
- Multiple pages: Overview, Details, Deep Analysis (last one optional)

### 7.4 Deliverables
- Complete `.pbix`
- Datasets used
- Documentation, max 5 pages: data sources, indicators built, visualisations used, overall objective

### 7.5 Logistics
- Submission: Classroom, Monday 30/11 midnight
- Defense: Tuesday 01/12 and 08/12, in person
- **Individual work**
- Counts toward the Power BI TP grade

### 7.6 ⚠️ The Power Query trap
The brief explicitly grades **Power Query** transformations. If dbt hands Power BI a perfectly clean star schema,
Power Query has nothing left to do and those marks are lost.

**Deliberately leave work downstream:**
- Country name → display-label mapping and region grouping
- Derived columns (unit value, value-capture gap, `is_bulk_origin` flags)
- Null handling on sparse reporter-months
- Deduplication of overlapping IOC balance-sheet revisions
- The date table (build in Power Query or DAX so it reads as work)

Document these as intentional layer-boundary decisions in the 5-page doc — and be ready to defend the boundary.

---

## 8. Data sources

| Source | Gives | Access | Mess |
|---|---|---|---|
| **UN Comtrade API** | Bilateral flows, HS 1509/1510, monthly, value + net weight | Free. No token: unlimited calls/day @ 500 records. Free token: 500 calls/day @ 100k records. Monthly queries capped to one year per call → paginate reporter × year | Low–med |
| **IOC balance sheets (PDF)** | Production, imports, consumption, exports per country per crop year (1,000 t) | PDFs on internationaloliveoil.org, ~15 years | **High** |
| **IOC monthly price bulletins** | Producer prices at named mills (Jaén, Bari…), extra-EU export unit values, EUR/100kg | Scattered across monthly HTML posts, format drifts over time | **High** |
| **ECB** | Historical EUR/USD | Free API | Low |
| **INS Tunisia** (optional, page 4) | Domestic retail prices / CPI | TBD | Unknown — verify before relying on it |

---

## 9. Star schema

Two fact tables at different grains sharing conformed dimensions.

**Facts**
- `fact_trade_flow` — grain (reporter, partner, hs_code, direction, month). Measures: `value_usd`, `net_weight_kg`.
  Unit value is **derived, not stored** (non-additive ratio).
- `fact_balance` — grain (country, crop_year). Measures: production, imports, consumption, exports.
- `fact_producer_price` — grain (market, month). Measure: EUR/100kg.

**Dimensions**
- `dim_country` — M49 code, name, region, `is_eu`, `is_ioc_member`, producer/consumer role, `is_bulk_origin`
- `dim_commodity` — HS code, grade (extra virgin / virgin / refined / lampante)
- `dim_date` — month grain
- `dim_crop_year` — bridge absorbing the boundary change (§10.2)
- `dim_flow` — import / export / re-export

---

## 10. ETL — the real problems (none invented)

1. **PDF table extraction** across ~15 years of inconsistently laid-out IOC balance sheets.
2. **The crop-year boundary moved.** 2012/13 ran 1 Oct → 30 Sep. 2022/23 runs 1 Sep → 31 Aug. Old and new sheets
   cannot be naively joined to a calendar date dimension. **Most interesting modelling decision in the project** —
   handle in `dim_crop_year`, be ready to defend it.
3. **Country harmonization** — Comtrade M49 codes vs IOC English names; Türkiye/Turkey; EU-as-bloc vs members.
4. **The EU footnote trap** — IOC EU figures are *extra-Community trade only*, not comparable to other countries'
   figures without adjustment. Easy to get silently wrong.
5. **Mirror-trade reconciliation** — reporter-pair discrepancies. Both a data-quality problem and a storytelling
   asset (what Tunisia reports exporting to Italy vs what Italy reports importing).
6. **Unit normalization** — 1,000 t vs kg; historical EUR/USD.
7. **Revision detection** — countries restate trade figures. An immutable date-partitioned raw layer catches it.

---

## 11. Dashboard narrative

**Page 1 — Global picture.** Production concentration, the 2023–24 spike and 2025 collapse, trade-flow map. Sets up
the question.

**Page 2 — Where the money is captured.** Unit value per kg by trade flow. Bulk-origin countries vs
bottling/re-export hubs. **This page carries the finding.**

**Page 3 — Tunisia drill-down.** Volume vs value captured, destination concentration, the mirror-statistics gap,
production volatility from alternate bearing years.

**Page 4 (optional) — Deep analysis.** Domestic vs export price divergence; affordability angle.

---

## 12. Stack

**Settled:**
- **Transform: dbt + DuckDB.** Highest signal per hour; maps 1:1 onto the required star schema; `tests` + `sources`
  give data quality and lineage docs for free.
- **Serving: DuckDB → Parquet → Power BI import.** Power BI reads Parquet natively. Do **not** attempt a live
  DuckDB/ODBC connection — rabbit hole, wrong side of the deadline.
- **Layering:** raw (immutable, date-partitioned Parquet) → staging → intermediate → marts.

**Open:**
- **Orchestration: Dagster vs Airflow.** Only blocks M6, which is droppable — so it does not block M1–M5. Build
  extractors as plain callable modules; orchestrate later. `[Likely]` Dagster is the better fit (asset graph suits
  this pipeline, lighter local dev, the lineage view is itself a portfolio artifact); Airflow has wider job-ad
  keyword presence but costs a day of setup. If undecided when M6 arrives, take Dagster and move on.

**Repo hygiene:** `.gitignore` from the first commit — raw landing zone, the DuckDB file, exported Parquet marts.
The `.pbix` too: binary, no useful diff, bloats the repo. If it must be tracked for submission safety, Git LFS.

---

## 13. DAX coverage checklist

The brief's examples are sales-flavoured (total, growth rate, monthly average). Cover each assessed archetype — but
**build only what advances the story plus whatever the rubric genuinely demands.** Ten measures where three carry
the narrative is metric theater and makes the dashboard noisier.

- [ ] **Simple aggregate** — total export value, total volume (`SUM`)
- [ ] **Non-additive ratio** — unit value = `DIVIDE(SUM(value_usd), SUM(net_weight_kg))`. Talking point: cannot be
      summed, must recompute per context
- [ ] **Time intelligence** — YoY growth (`SAMEPERIODLASTYEAR` / `DATEADD`)
- [ ] **Rolling average** — 12-month rolling mean unit value
- [ ] **% of total with filter-context manipulation** — Tunisia's share of world exports (`ALL` / `ALLSELECTED`)
- [ ] **The headline measure** — value-capture gap: bottled re-export unit value − bulk-origin unit value
- [ ] **Data-quality measure** — mirror discrepancy % between reporter pairs
- [ ] **Volatility** — production standard deviation across crop years (alternate bearing)
- [ ] **A KPI with a target** — so the gauge visual the brief asks for has a reason to exist
- [ ] **Calculated columns** only where genuinely warranted — be ready to justify column vs measure

---

## 14. First session agenda

1. Agree the Comtrade pull scope: reporters, HS codes, year range, annual vs monthly.
2. Decide the raw-layer file layout and partitioning before writing the extractor.
3. Write the extractor together, step by step.
4. **Run the weight null-rate profile (M1 gate) and look at the result together before anything else is built.**
