# DECISIONS.md

Decisions log. Every entry is a paragraph of the 5-page doc, so record the reasoning, not just the outcome.
Format: context, options, decision, reasoning, consequences. Newest at the bottom.

---

## D1 — M1 Comtrade pull scope (decided 2026-11-14)

**Context.** The headline finding is unit value = `primaryValue` / `netWgt`. M1 is a gate: is weight populated
well enough to compute it? The brief assumed monthly grain and unlimited unauthenticated calls.

**Evidence gathered before deciding (read-only probes, nothing landed):**
- No-token preview endpoint returned HTTP 429 after about 3 calls. The brief's "unlimited calls" claim does not hold.
  A free subscription key is required and works (authenticated call returned HTTP 200).
- Tunisia, HS 1509, 2023, exports to World, yearly: `primaryValue` = 1,207,609,004.78 USD, `netWgt` = 0.0, `qty` = 0.0.
  The row carries `isAggregate = true`, `isReported = false`, so it is a Comtrade-computed World total. Weight may
  still exist on the individual partner rows. This is one row, so it is a signal, not a conclusion.
- Tunisia, monthly, Jan 2022 and Jan 2023: 0 rows. Only two months were tested, so "no monthly data" is unproven.

**Options.**
- A. World-level only. Cheap, but says nothing about bilateral weight coverage (needed for the mirror-trade gap and
  Tunisia's destination concentration).
- B. Bilateral for all reporters. Answers everything. Cost is lower than first estimated: one call returns up to
  100k records with a key, so a single year of bilateral for about 20 reporters is roughly 20 calls.
- C. World-level for all reporters, bilateral for Tunisia, Italy and Spain only. Rejected: it assumed that if
  these three are fine the rest are fine, which is unsupported because weight reporting is a per-country practice.

**Decision.**
- **Frequency: yearly for all reporters.** A mixed yearly/monthly fact table would change the grain, which the brief's
  stop condition reserves for a joint decision. Monthly availability gets a separate check after the yearly profile.
- **World-level (partner = World)** rows for all reporters, 2012–2025.
- **Bilateral rows for all reporters in 2023.**
- All responses land untouched in the raw layer (layout decided in a later entry).

**Consequences / open items.**
- Monthly grain in the brief (§9, `dim_date` at month grain, 12-month rolling average) is now provisional. It depends
  on the monthly availability check. If monthly is unavailable for key reporters, the rolling-average measure and
  the grain of `fact_trade_flow` need re-deciding.
- World rows are sums of the bilateral rows. Loading both into one fact table would double-count. Settle at M2.
- If Tunisia's weight is confirmed missing at partner level too, the candidate fallback is importers' reported
  weight (mirror data) or IOC volumes at a coarser grain. That is a data-model decision to take after the profile.
- Reporter list, HS vintage, raw layout, empty-response policy and the null-rate definition are still open.

**Findings after D1 (probes, not landed):**
- One authenticated call (yearly, 2023, World partner, HS 1509+1510, both flows, no reporter filter) returned 7,935
  rows covering 167 reporters. The API accepts a reporter-free query and comma-separated lists.
- "World" queries do NOT return one row per reporter-flow-commodity. Spain returned 227 rows for the same year,
  flow and HS code (an earlier note here said "about 14"; that was an artifact of printing only the top 25 rows),
  varying by `customsCode` (C00, C06, C07, C20), `partner2Code` and `motCode`. Turkey and Portugal
  also repeat, some rows with identical values. A clean total needs filters (`partner2Code=0`, `motCode=0`, a
  chosen `customsCode`) or deduplication downstream. The meaning of each `customsCode` value is not yet verified.
  Raw must keep every dimension; the filtering rule is an open decision (staging vs Power Query).
- In that sample Spain, Italy, Greece, Portugal and Turkey have weights populated; Tunisia is the standout with
  `netWgt` = 0.

---

## D2 — Reporter scope (decided 2026-11-14)

**Context.** D1 fixed the time and level of the pull but left open which reporters. A first proposal selected the
bilateral set by a rule (reporters covering 95% of world export or import value, plus Tunisia, Italy and Spain).

**Options.**
- A. Hand-picked list of about 20 reporters. Rejected: relies on my guess of which countries matter.
- B. All reporters at World level, hand-picked list for bilateral. Rejected: same guess, narrower.
- C. All reporters at World level, bilateral for a 95%-value group. Rejected after a second opinion (Opus
  subagent) and a rough web check (Haiku subagent):
  - It contradicted D1, which already said bilateral for all reporters in 2023.
  - Selecting reporters before the M1 gate biases the gate: weight reporting is a per-country practice.
  - Value ranking favours high-price hubs and drops the small bulk-origin exporters the finding is about
    (Morocco was about $49M in 2023, under 0.5% of world exports).
  - The Tunisia fallback (importers' reported weight) needs every country that buys from Tunisia.
  - Cost is not a constraint: a World-level call returns all 167 reporters in one go (about 47 rows each), so
    bilateral for all of them is a handful of calls, not hundreds.
- D. (chosen) No reporter filter.

**Decision.**
- **World level:** every reporter, 2012–2025 (as D1).
- **Bilateral 2023:** every reporter, chunked by flow and HS code so no single call approaches the 100k-record cap.
- **Fail loudly:** log the row count of every call; a response at or near the cap is treated as a failure and the
  call is split. Zero-row responses are handled by a separate decision (empty-response policy).
- Size-based selection (top-N, `is_bulk_origin`) moves to the dashboard layer (Power Query / DAX), never into extraction.

**Open items.**
- `breakdownMode=classic` may return only the clean total rows (C00, motCode 0, partner2Code 0), which would solve
  the duplicate-row problem at the source. Untested (`[Guessing]`). To be tested in the extractor step. Raw keeps a
  full pull for audit regardless.
- The user approved D2 on the understanding that problems found later are handled then.

---

## D3 — Commodity granularity and HS vintage (decided 2026-11-14)

**Context.** HS (Harmonized System) is the worldwide product code. HS4 = broad heading (1509 olive oil, 1510 other
olive oils); HS6 = detail (HS2022: 150920 extra virgin, 150930 virgin, 150940, 150990 other, 151010, 151090;
before 2022: 150910 virgin, 150990 other, 151000). The 2022 revision changed the HS6 codes, not the HS4 ones.

**Evidence (read-only probes, nothing landed):**
- Tunisia 2023 exports, World: HS4 1509 = 1,207.6M USD with netWgt 0 (isAggregate=true). The HS6 lines
  (150920, 150930, 150940, 150990, all customsCode C00, motCode 0, partner2Code 0) sum to 430.1M USD and 56.1M kg.
  The other 777.5M USD (about two thirds) exists in no returned variant at HS6.
- Italy 2023 and Spain 2023: HS4 equals the HS6 sum to the dollar, weights present at both levels.
- Tunisia 2019: HS4 (466.5M USD, 163.4M kg) equals the HS6 sum (150910 + 150990, vintage H5). So the problem is
  specific to Tunisia 2023, not to Tunisia in general.
- `isReported` is False on every row seen, so it does not flag the gap.

**Options.** A: HS4 only (would show Tunisia 2023 as weight 0 and hide the HS6 weights). B: HS6 only (would present
430M of 1,208M as the full picture, with plausible unit values and no warning). C: both.

**Decision: C. Pull HS4 and HS6, each as reported (keep `classificationCode` per row, no conversion to one vintage).**
- HS4 is a reconciliation check, not a second source of facts: per reporter-year, HS4 value vs sum of HS6 value. Where
  they agree HS4 adds nothing; where they differ (Tunisia 2023) it exposes missing value.
- HS4 and HS6 rows stay in separate raw files. Which one feeds the fact table is decided at M2 (stop condition:
  grain). Summing both would double-count.
- As-reported vintage keeps raw faithful; a mapping table for the 2022 HS6 change belongs in staging. `[Likely]`
  better than trusting Comtrade's own conversion to keep weights intact; untested.

**Consequences / open items.**
- The M1 gate is per reporter-year. Tunisia 2023 (the year the story needs) cannot be computed from Tunisia's own
  reports. Fallback candidates: importers' reported weight (mirror data) or IOC volumes. Decide after the profile.
- New data-quality check to keep: HS4 vs HS6-sum reconciliation per reporter-year.
- Why Tunisia 2023 is missing two thirds at HS6 is unknown (`[Guessing]`: reported at HS4 only).

**Estimate of Tunisia's missing 2023 weight (Haiku subagent, rough; not a decision, not for the model):**
- Mirror data (importers' reports of HS 1509 imports from Tunisia, 2023, C00/0/0, 77 reporters, all unique):
  954.66M USD (CIF), 156.63M kg, implied 6.10 USD/kg; 73 of 77 reporters have weight, covering 99.1% of mirror
  value. The mirror covers only about 79% of Tunisia's own reported value (954.66M of 1,207.6M).
  Scaling Tunisia's 1,207.6M USD at 6.10 USD/kg implies about 198,000 t of total export weight.
- Public sources (search snippets only, no pages fetched): ONH crop-year 2022/23 about 194,600 t, 2023/24 about
  195,400 t. Crop year is not calendar year. Calendar-2023 estimate about 190,000 to 200,000 t, about 6.2 USD/kg.
- The two roughly agree. Plausible range for total Tunisia 2023 HS 1509 export weight: 185,000 to 205,000 t
  (about plus or minus 10%). Tunisia's own HS6 lines cover 56,100 t of it, so about 130,000 to 150,000 t is
  missing from Tunisia's own report. (The subagent's report said "195 to 200 kt missing"; that is the total, not
  the missing part.)
- Caveats: mirror values are CIF (a few percent above FOB), timing differences at year ends, the scaling assumes
  the unreported part has the same price mix as the mirror (`[Guessing]`), the ONH figures are a secondary citation.
- Consequence: a usable fallback exists for Tunisia 2023 weight (mirror unit value), but any unit value built on it
  must be labelled an estimate on the dashboard. Whether to use it, and where (staging vs Power Query vs DAX), is a
  layer-boundary decision for after the profile.

---

## D4 — Raw-layer format and layout (decided 2026-11-15)

**Context.** Raw is the one layer that cannot be rebuilt: it is the record of what Comtrade said on the day we
asked. Constraints from earlier decisions: HS4 and HS6 in separate files (D3); calls chunked by flow and HS code and
split by reporter when near the 100k-record cap (D2); countries restate figures, so re-pulls must never overwrite.

**Options.** A) API response as received (JSON, gzip) plus metadata. B) Parquet at extraction (the brief's §12
wording). C) both. Second opinion from an Opus subagent agreed with A and found several flaws in the first layout.

**Decision: A. This deliberately overrides the brief's "raw = date-partitioned Parquet".** Reasons: raw stays
literally untouched; a schema change cannot break the landing step; Comtrade columns that are often all null
(`qty`, `altQty`) are exactly what breaks type guessing at landing. Staging converts to Parquet.

**Layout.**
```
data/raw/comtrade/run=<UTC timestamp, e.g. 20261115T103000Z>/
  _manifest.jsonl     one line per call: request (sorted params, no key), HTTP status, API row count,
                      at-cap flag, hash of the sorted `data` array, file path. Failed calls get a line, no file.
  _SUCCESS            written last; staging reads only runs that have it
  mode=classic|full/level=world|bilateral/hs=hs4|hs6/flow=X|M/period=YYYY/chunk=NN/response.json.gz   (mode added by D6)
```
- One file per API call. Written under a temp name and renamed when complete. Error bodies never become
  `response.json.gz` files. Never overwritten; zero-row responses are saved (policy decided separately).
- `run=<timestamp>` replaces `ingest_date` plus a suffix: Windows-safe (no colons), unique per run.
- Hash covers only the sorted `data` array. The response wrapper carries `elapsedTime`, which changes on every call,
  and gzip headers carry a timestamp, so hashing bytes would flag every re-pull as a revision. Write gzip with
  mtime 0.
- `chunk=NN` is a batch of reporters; the reporter list lives in the manifest, not the path.

**Consequences / rules for staging (to be tested in the extractor step).**
- Read only runs that contain `_SUCCESS`. Runs are rarely complete snapshots (daily call cap, HTTP 429), so the
  "latest version" is computed per request key from the manifest, not per run.
- DuckDB's JSON reader has a default maximum object size (believed 16 MB) and one response is one object. Raise the
  limit or parse in Python; test on the largest bilateral file before building on it.
- Revision diffing is not built before submission (low payoff for pulls a few days apart); the hash is stored now so it
  can be added if time allows (M6, droppable).
- The call budget (500/day) means the full pull spans more than one day or must be batched carefully. World level is
  about 56 calls (14 years x 2 HS levels x 2 flows); the bilateral chunk count depends on row sizes not yet measured.

---

## D5 — Empty and bad responses (decided 2026-11-15)

**Context.** The brief's stop-condition example: what to do when a reporter returns nothing for a year (skip,
null-fill, fail loudly). Tested against the live API (about 30 calls, spaced 5 s apart) and reviewed by an Opus
subagent.

**Evidence (all `[Certain]` from returned data unless marked):**
- Bad reporterCode or flowCode (also inside a list) returns HTTP 400 with an error body.
- Invalid cmdCode (e.g. 123456) or period (1900) returns HTTP 200, count 0, error '' (looks like "no data").
- Invalid values inside a multi-value list for period or cmdCode are silently dropped
  (`period=2023,1900` returned 2023 only; `cmdCode=1509,150999` returned 1509 only).
- An unknown parameter name (`foo=1`) is silently ignored and returns the unfiltered result.
- Truncation is silent: `maxRecords=10` returned count 10 with no flag. `[Likely]` the 100k cap behaves the same.
- Valid but unreported combinations also return HTTP 200, count 0 (Mongolia 2023 exports, Tunisia 2025 exports).
  Tunisia monthly returned 0 rows in Jan 2019, Jan 2022 and Jan 2023.
- The same all-reporters call repeated 3 times over about 2.5 minutes returned identical data (weak evidence, n=3).
- Reporters with HS 1509 exports to World (C00/0/0): 119 in 2023, 116 in 2024, 98 in 2025.
- A public reporter reference list exists (256 entries, isGroup flag, no key). It is the universe of possible
  reporters, not the list of who is expected to report.
- `cmdCode` 9999 and 999999 are real Comtrade codes (they return rows), so they are bad typo tests.
- Bilateral pulls also contain partner=World rows (3,917 of 17,313 in one test).

**Options for a zero-row response.** A skip (loses evidence), B land it and record it, C null-fill (invents data,
breaks raw immutability, rejected), D fail loudly (too noisy: small reporters legitimately return nothing).

**Decision.**
1. **Pre-flight allowlist before any call:** known parameter names only; flow X or M; periods 2012 to 2025; HS codes
   from a fixed list per vintage; reporter codes from the reference list; `breakdownMode` in {classic, full} (added by D6; flow codes under review in D7). Anything else aborts the run before any
   call. This is the only defence against silently dropped list values and ignored parameter names.
2. **Explicit `maxRecords` on every call.** A response with count equal to it is an at-cap failure and the call is
   split by reporter chunk (D2).
3. **A call is OK only if** HTTP 200, the body parses, `error` is empty and a `data` array exists. Explicit request
   timeout. Otherwise three attempts with backoff, then a manifest line with no file.
4. **Land every zero-row response** (D4 layout) with `rows=0` in the manifest. "No data" is its own category in the
   profile, never zero trade. Empties are not retried (saves the 500 calls/day budget; a top-up run catches them).
5. **Canary and coverage.** Each run makes one known-good call (Italy 2023, HS 1509, exports) that must return rows;
   any all-reporters World call for a year up to 2023 must return rows. Coverage (reporters present per year,
   expected from neighbouring years, universe from the reference list) is a column in the profile, not a pass/fail rule.
6. **Row-vs-request check** (every returned row matches the filters sent) is kept as a cheap extra, but it does not
   catch typos, since the API drops bad values before filtering. It is not presented as a typo catcher.
7. **Amends D4:** staging trusts every file whose manifest line says `ok` with a matching hash. `_SUCCESS` only
   means the run finished its planned calls. Staging drops partner=World rows from bilateral pulls.

**Consequences / open items.**
- Tunisia has no 2025 yearly data in Comtrade and 2025 has fewer reporters (98 vs 119 in 2023). The 2025 collapse
  cannot be shown for Tunisia from Comtrade alone; the dashboard needs a caveat or an IOC-based fallback (later decision).
- The allowlist is maintained by hand; a new legitimate HS code means editing it.
- `breakdownMode=classic` (D2 open item) returned 1 row instead of 227 for Spain and 3,155 instead of 17,313
  bilateral import rows, equal to the C00/0/0 subset. Whether to use it by default is the next decision (D6).

---

## D6 — Classic breakdown by default, full breakdown as an audit (decided 2026-11-15)

**Context.** By default Comtrade returns many rows per reporter-flow-commodity, varying by `customsCode`,
`motCode` (transport mode) and `partner2Code`. `breakdownMode=classic` returns the clean total only. This amends the
D1/D2 wording "raw must keep every dimension" and "a full pull for audit regardless".

**Evidence (live API, a Haiku subagent and an Opus subagent; `[Certain]` from returned data):**
- Spain 2023 exports to World: 227 rows in the full pull vs 1 in classic; the classic row equals the
  C00/motCode 0/partner2Code 0 row. Italy and Tunisia return a single row even in the full pull, so the breakdown
  exists for some reporters only.
- Spain's customs codes: C00 total 4,342.9M USD; C03 (outright exportation) 1,929.0M, C06 (inward processing) 70.0M,
  C07 (outward processing) 0.7M, C20 (CPC n.e.s.) 2,343.2M. C03+C06+C07+C20 equals the C00 total in value and weight.
  The extra rows are a partition of the total, not extra trade. Inward processing is about 1.6% of Spain's exports,
  so the customs breakdown does not carry the bottle-and-re-export story.
- Bilateral imports, all reporters, 2023, HS 1509: 3,155 rows / 2.8 MB in classic vs 17,313 rows / 15.5 MB in full;
  classic equals exactly the C00/0/0 subset. The full file is just under DuckDB's believed 16 MB object limit.
- Reference files: `CustomsCodes.json` and `ModeOfTransportCodes.json` (public, no key). Mode codes: 0 total, 1000 air,
  2100 sea, 3100 rail, 3200 road, 9200 postal, 9300 self-propelled.

**Options.** A classic only; B full breakdown for everything (staging filters duplicates, filter rule is a
dbt vs Power Query choice, files near or over the DuckDB limit); C classic default plus a full pull for a 3-reporter
audit (Tunisia, Italy, Spain). C was revised after the second opinion: the 3-reporter sample re-proves what is
already shown, repeats the D2 objection (picking reporters by story importance) and does not test coverage or
older years; and only Spain actually has breakdown rows.

**Decision.**
- **Classic is the default for every main pull** (`mode=classic`).
- **Audit:** an all-reporter full-breakdown pull, stored under `mode=full` and never fed into the fact table:
  World 2023 and one older year (e.g. 2015), both flows, HS4 and HS6, plus bilateral 2023 exports at HS4
  (about 4 to 6 calls). Checks: every full-breakdown key has a clean total row (anti-join against the classic
  keys), classic equals C00/0/0, the extra rows add up to the total, and older years behave the same.
- Staging builds facts from `mode=classic` only.

**Amendments.**
- D4: path gains a `mode=classic|full` segment; the manifest's sorted request key includes `breakdownMode`, so an
  audit file can never be taken as a newer version of a classic call.
- D5: `breakdownMode` is on the allowlist; a classic file containing any row other than C00/0/0 fails the call;
  the 5x smaller files reduce chunk counts and the call budget estimate.
- D1/D2: "raw keeps every column of each response; full-breakdown rows are an audit sample". The D1 note that raw must
  keep every dimension is superseded.

**Consequences / open items.**
- Classic removes one "remove duplicates" candidate from the Power Query work (brief §7.1/§7.6). The remaining
  guaranteed downstream dedup is the IOC balance-sheet revisions (M5, the riskiest milestone). Whether to keep the
  bilateral partner=World drop in Power Query as a guaranteed dedup step is a layer-boundary choice, still open.
- If the audit finds a key without a clean total row, a top-up pull in full breakdown is needed for that case.
- The largest audit file may exceed DuckDB's 16 MB object limit; if so, staging reads it via Python.
- Full pulls can time out (one Spain full pull failed with no HTTP status and succeeded on retry): explicit timeout
  and retry stay in D5.

---

## D7 — Re-export flows (decided 2026-11-16): skip for now

**Context.** Comtrade has four flows: M import, X export, RX re-export, RM re-import. D5's allowlist allows X and M
only, while the brief's `dim_flow` lists import / export / re-export.

**Evidence (live API; Opus subagent with sources, figures `[Certain]` from its calls, sources not fetched by me):**
- With classic mode, 2023, HS 1509, World partner: RX has 26 reporters (Spain 363.1M USD / 53,200 t, Italy 210.1M USD /
  29,400 t, USA 41.4M, UAE 13.5M); RM has 11 reporters (Spain 8.8M USD); RX for HS 1510 has 11 reporters.
- **RX is a part of X, not an addition to it.** Comtrade defines X = DX + RX + XIP + XOP and M = FM + RM + MIP + MOP.
  Spain 2023: DX 3,909.1 + RX 363.1 + XIP 70.0 + XOP 0.7 = 4,342.9M USD = X exactly (weights 661.3 vs 661.4 kt);
  Spain 2019 and Italy 2019 tie the same way. The brief's three-way `dim_flow` would double-count if summed.
- IMTS 2010 para 2.18 defines re-exports as exports of foreign goods previously recorded as imports, tested by
  origin, not by "no processing". In concept, bottled imported oil leaving Spain can be a re-export, but in practice
  it is rarely flagged RX: Italy imported about 400.6 kt and exported about 284.3 kt in 2023 but flagged only 29.4 kt
  as RX. RX therefore badly undercounts the hub flow and cannot carry the finding. (An earlier explanation in chat that
  bottled oil is "an ordinary export, not a re-export" was only half right.)
- Spain 2019 HS4 X and DX have `netWgt` = 0 while RX has weight: missing weight is not only a Tunisia problem.

**Options.** A skip (allowlist stays X and M); B pull RX and RM at World level, HS4, classic (about 28 small calls) as an
"of which" measure; C model re-exports in the fact table now (rejected: double-counting).

**Decision: A, skip for now.** Reason: it does not advance the finding, the evidence needed for the defense is already
logged here, and M1 is behind schedule. Reversible: a later pull is cheap.

**Rules and consequences.**
- **Never add X and RX, or M and RM.** `dim_flow` is import / export only; re-export, if added later, is an "of which"
  measure of exports.
- World X already counts the same oil more than once along a trade chain (Tunisia to Italy, then Italy to the USA).
  This is inherent to customs data, not caused by RX.
- If added later: allowlist gains RX and RM (and DX, XIP, XOP for an X = sum-of-parts check); the HS4 vs HS6
  reconciliation should run per flow; the IOC world-export reconciliation uses X only.

---

## D8 — Framing of the central finding (decided 2026-11-16)

**Context.** Brief §1 says Italy and Spain import oil, bottle it and "re-export at a large multiple", and §13 names a
headline measure "bottled re-export UV minus bulk-origin UV". Evidence gathered during M1 does not support a large multiple.

**Evidence (an Opus subagent's Comtrade calls and arithmetic, 2023; not re-verified by me):**
- US imports of extra virgin oil (HS 150920), same border / HS6 / CIF valuation: Italy 6.96, Spain 6.52, Tunisia 5.71
  USD/kg. Ratios Italy/Tunisia 1.22x, Spain/Tunisia 1.14x (Tunisia 12 to 18% cheaper).
- Italy's average import price about 6.36 USD/kg vs its extra-EU extra virgin export price 8.03: 1.26x.
- Spain exports at about 6.57 and Italy at about 7.77 USD/kg (HS 1509 total) vs Tunisian oil arriving at 5.55 and 6.38
  (CIF, mixed grades).
- Italy imported about 400.6 kt (about 2.55B USD) and exported about 284.3 kt (about 2.21B USD): trade data cannot show
  "capture", only gross price differences. Spain's 661 kt of exports are mostly its own domestic oil.
- HS6 has no bottled-vs-bulk split; RX undercounts the hub flow (D7).

**Options.** A keep the brief's framing and let the data decide (invites choosing the answer after seeing the data).
B "dollars captured" = price gap x hub volume (rejected: multiplies a gap measured on imported oil by volumes that are
mostly domestic oil, mixes CIF and FOB, a gap is not a margin, double counting along trade chains). C add IOC price
bulletins to split bulk from bottled (too costly and uncertain before 30 Nov; stays optional after M5).

**Decision: B' (origin price discount), with the threshold rule fixed before looking at the data.**
- **Measure:** origin price discount = 1 - UV(Tunisia) / UV(hub), at the same importer and the same HS6 code.
  Labelled on the dashboard "border price gap, not margin".
- **Candidate headlines:** (1) "Same oil, cheaper passport": Tunisia's discount at the same border and whether it
  widened or narrowed through the 2023-24 spike and the 2025 fall. (2) "Tunisia sells volume, others sell price":
  Tunisia's share of world export volume vs its share of value, plus destination concentration (mirror data).
- **Test in the first .pbix:** one line chart of export unit value by year, 2012-2025, HS4, partner World, for Tunisia,
  Spain, Italy, Greece and Portugal, plus a `Hub/Tunisia UV ratio` measure that returns BLANK where weight is 0.
- **Rule (fixed now, `[Guessing]` on the thresholds):** if the ratio stays below about 1.5 in every year that has
  weight, the "large multiple" framing is dropped. If it reaches 2 or more in some years, it is kept and those years
  are named.

**Limits and consequences.**
- The same-border comparison exists for 2023 only (D1 pulls bilateral rows for 2023). The time series uses World-level
  unit values, which are FOB vs FOB but not same-market.
- Tunisia's 2023 World-level weight is missing (D3), so the ratio is blank in the spike year unless the mirror-based
  estimate (about 195 kt, about 6.1 USD/kg, plus or minus 10%) is used and labelled as an estimate.
- The brief's §1, §11 (page 2) and §13 (headline measure) wording is superseded by this entry. The brief file itself is
  not edited unless the user asks. The "bottled re-export UV minus bulk-origin UV" measure cannot be computed.
- Optional later idea (not checked): US tariff lines split extra virgin oil into container under 18 kg (bottled) and
  bulk; US Census import data at that level could test bottled-vs-bulk directly if reachable without a login.

---

## D9 — How the M1 weight gate is measured (decided 2026-11-16)

**Context.** The M1 gate asks whether `netWgt` is populated well enough to compute unit value. A first definition
(weight missing = `netWgt` null or 0 on the HS4 row; labels usable/partial/unusable at 90% and 50%; pass if Italy and
Spain are usable in at least 10 of 13 years) was reviewed by an Opus subagent that ran 8 test calls (figures
`[Certain]` from its returned data, not re-run by me).

**Evidence (exports, 2012-2024, five chart reporters, HS4 and HS6, classic, World partner):**
- Italy: complete in 13 of 13 years, no estimated weights.
- Spain: HS4 weight 0 in 2012, 2016, 2019 (HS6 lines with weight cover 23%, 22%, 81% of value). 2014: HS4 says 1,126 kt,
  HS6 lines sum to 887 kt. 2016: `netWgt` 0 but `qty` 924.5 kt in kg (`qtyUnitCode` 8), 3.81 USD/kg; Greece 2017 same
  pattern. Under the first definition Spain would have failed its own gate (9 of 13).
- Tunisia: 2012-2022 complete. 2023: 36% of value covered; the covered lines give 7.67 USD/kg, above Spain's 6.57,
  which would reverse the finding (confirms "partial coverage = blank"). 2024: HS4 weight 0 but HS6 lines cover 100% of
  value (156.7 kt, 9.98 USD/kg vs Spain 8.29), every line flagged as estimated weight.
- Portugal 2019: HS4 shows 175.9 kt (estimated) while the main HS6 line (90% of value) has no weight; an HS4-based
  check would wrongly pass. Portugal's main line is estimated in 10 of 13 years, Greece's in 5; counting only
  reported weights Portugal is usable in 3 of 13 years.
- HS4 vs HS6 value matches within 0.03% in 63 of 65 reporter-years; coverage is all-or-nothing (100% or 81% and below).
  But 21 of 119 reporters mismatch in 2023 exports (e.g. Argentina 218M at HS4 vs 4M at HS6).
- All reporters, 2023 exports: 12 of 119 have value but no weight = 1,393.9M USD, 11.7% of world value (Tunisia 10.2%,
  France 114M, Lebanon 37M, Egypt 20M). 2023 imports: 27 of 167, 1,084M USD, 9.1%. 2016 exports: 5 reporters, 48.8%
  of world value (Spain). Estimated weight is 22% of world export value and 67% of world import value (HS4, World).
- A 13-year `period` list was rejected with HTTP 400 (`[Likely]` cap of 12 periods per call).

**Decision.**
- **Coverage is computed on HS6 rows.** Weight = `netWgt`, else `qty` when `qtyUnitCode` = 8 (kg).
- **Four classes** per reporter x year x flow:
  - Reported: at least 99% of value has weight, no estimated line carries more than 10% of value, and the HS6 value
    sum is within 0.5% of HS4.
  - Estimated: fully covered but flagged estimated; drawn with a distinct marker and kept out of the headline.
  - Missing.
  - No data (never counted as 0% coverage).
- Row share and the 50% band are dropped. Weights are compared at HS6 only; HS4 vs HS6 is compared in value (0.5%).
- **Unit value is computed only where weight exists; partial coverage shows blank**, never "slightly off".
- **Pairwise gate** (the headline is a ratio, so both countries must report): passes if Tunisia-Italy and Tunisia-Spain
  each have at least 5 years where both are Reported. On the sample both pass (Tunisia-Italy 11 years, Tunisia-Spain
  6: 2013, 2015, 2018, 2020-2022).
- **The M1 profile also includes** an all-reporter yearly "share of world value with weight", by class, for headline 2.
- 2025 is excluded from pass/fail and labelled incomplete on the chart (98 reporters vs 119 in 2023).

**Caveats.**
- The pass line was set after seeing sample data, so it is partly post-hoc. Defence: the changes fix wrong definitions
  (HS4 base, ignored `qty`), not thresholds adjusted to pass, and the pairwise rule follows from D8's ratio measure,
  which was set first. The "at least 5 years" line is a guess (`[Guessing]`).
- Estimated weights may be partly circular if Comtrade derives them from value (`[Guessing]`): unit values built on
  them could shrink the discount. Importers' weights, used by the mirror fallback, are 67% estimated at world level.
  Before the Tunisia mirror fallback (D3, about 195 kt at about 6.1 USD/kg) is trusted, check whether the importers'
  weights in that estimate are reported or estimated. Not yet checked.
- These numbers come from ad hoc scripts. The real pipeline must reproduce them as the M1 output.

**Amends D5.** Period lists in a request must be chunked to at most 12 periods (the allowlist and the chunk planner
enforce it); `qty`, `qtyUnitCode` and `isNetWgtEstimated` are kept in raw and used in staging.

---

## D10 — Project setup (decided 2026-11-16)

**Context.** Last decision before the extractor. Schedule is tight (first .pbix due about 18 Nov, no data landed yet),
so setup stays minimal.

**Decision.**
- `uv` project, Python 3.11. Dependencies for now: `httpx` (API calls), `duckdb` (profile), `python-dotenv` (`.env`).
- **`dbt-duckdb` is deliberately not installed yet**: not needed before M2, and an install problem on Windows would cost
  time now. Test the install early in M2.
- Layout: `pyproject.toml`; `src/oliveoil/` with `allowlist.py` (D5 pre-flight checks, 12-period chunking), `client.py`
  (5 s throttle, explicit timeout, retries, cap check), `landing.py` (raw files, manifest, `run=<timestamp>` layout
  from D4), `plans.py` (World 2012-2025, bilateral 2023, audit from D6), `pull.py` (runs a plan); `sql/profile/` for the
  D9 gate queries run with DuckDB; `data/` ignored by git.
- No unit-test suite. "Test" here means `dbt test`, the reconciliation and a visual check (brief §2.3). A few small
  self-checks only for the allowlist and the manifest, the silent-failure guards from D5.
- First commit (only when the user asks): `.gitignore`, the brief, `DECISIONS.md`, `pyproject.toml`, the `src/` skeleton.
- Extractors are plain callable modules; orchestration (Dagster) is deferred to M6, which is droppable.

**Rejected.** Installing dbt now (install risk, no use before M2); notebooks (retry, manifest and guard logic is
awkward there); reusing the subagents' ad hoc scratchpad scripts (kept only as reference numbers to check the
pipeline against).

---

## D11 — Fixes from the extractor code review (decided 2026-11-19)

**Context.** A Sonnet subagent built the M1 extractor from D1-D10. A review of all the code (no real API call yet)
found ten possible bugs. Each was decided one by one. The common rule: no silent failure. A problem either stops the
run, or the pipeline picks a safe default and says so. Silent data loss or double counting is never acceptable.

**Decisions.**
1. **Duplicate rows stop the profile.** A reporter-split pull and an unsplit pull of the same call have different
   request keys, so "newest per request key" (D4) keeps both and doubles every value. Splits are unlikely at our row
   counts, so this is detected, not resolved: a grain guard runs before the gate and stops on any duplicate.
   Rejected: resolving it per "call slot" (30-40 lines, only needed if a split ever happens).
2. **An empty re-pull does not replace good data. Amends D4 and D5.4.** If the newest ok file for a request key has
   0 rows and an older ok file has rows, the older non-empty file is used and the profile prints a warning listing
   every such override. Reasoning: an empty 200 after a non-empty one is far more likely a glitch than a real
   withdrawal; the warning keeps the rare real withdrawal visible. Rejected: silent fallback (hides real withdrawals),
   stop-and-ask (fits D4/D5.4 as written but turns an expected glitch into manual work).
3. **The estimated flag follows the weight's source (clarifies D9).** Weight from `netWgt` uses `isNetWgtEstimated`;
   weight from `qty` (kg) uses `isQtyEstimated`. Before, `qty`-based weights were always "reported", which bypassed
   D9's rule. The field name is to be confirmed on the first real response.
4. **Minimal data contract on classic rows (tightens D6).** A classic row missing `customsCode`, `motCode` or
   `partner2Code` fails the call; values are compared as text, so `"0"` and `0` both pass. If the assumption is wrong,
   the canary fails on the first call (cost: one call). Production systems do the same with declared schemas
   (Pydantic, JSON Schema, dbt contracts) and quarantine tables; at about 72 calls, hand-written checks and failing the
   whole call are enough.
5. **The gate reads world files only.** DuckDB reads each response as one JSON object with a 32 MB limit, and one
   oversized file would block the whole read. The gate never uses bilateral rows, so it no longer reads them. The
   profile prints the largest file size per run; the D4 "test on the largest bilateral file" item stays open for the
   mirror query. D6 measured 3,155 classic bilateral rows in 2.8 MB, so the limit is probably not a problem.
6. **Verification problems stop the profile (enforces D5.7).** A missing file or a hash or row-count mismatch means
   raw immutability (D4) was broken, so nothing downstream is trusted. Unlike fix 2, there is no safe automatic choice:
   automatic fallback is for expected glitches, a hard stop is for broken guarantees.
7. **Request budget per run (enforces D4).** The client counts every HTTP request (retries, splits and reference
   downloads included) and stops the run at 450. The counter is per run, not per day.
8. **Quota stop.** The free key allows 500 calls/day and also throttles at about 1 call/second (UN Comtrade wiki,
   `[Likely]`). A throttle 429 clears in seconds; a quota 429 does not. So 429 is still retried, and the run stops only
   if a call ends failed after any attempt got a 429.
9. **A cap-hit parent call is not a failure.** Its split halves carry the data; the manifest summary counts failed as
   `not ok and not at_cap`.
10. **Known limitation, not fixed:** `pull reference` needs a key in `.env` although the download is public. Nobody
    else runs the pipeline.

**Clarifications of earlier entries (from the build).**
- D6: the audit is 9 calls, not "about 4 to 6": flows are pulled separately to fit the D4 `flow=` folder.
- D2/D4: "chunk" is a reporter batch, used only when a response hits the cap. One call per (hs level, flow, year).
- D5.5: an empty canary fails the run; an empty all-reporter World call for a year up to 2023 is landed (D5.4) and
  raises an alarm instead of failing.
- `_SUCCESS` is written even if some calls failed, as D5.7 defines it.

**Consequences.** The first real pull is still the first true test: field names, file sizes and the reporter
reference layout have only been checked against synthetic data.

---

## D12 — M1 gate result and gate scope: HS 1509 only (decided 2026-11-19)

**Context.** First real pull: `world` plan, run `run=20261119T085642Z`, 57 of 57 calls ok on the first attempt, no
empty responses, no warnings, no cap hits (largest file 809 rows, 0.73 MB). Before the pull, the allowlist caught a
wrong Italy code (381; the reference list says 380); fixed in code, no call spent. Every field the code assumed exists
in real rows, including `isQtyEstimated`.

**Evidence.**
- Measured on HS 1509 + 1510 (as built), the gate passed with Tunisia-Italy 11 years and Tunisia-Spain 5, below D9's
  sample (6). Cause: HS 1510 (olive-pomace oil) lines with value but no weight. Italy 2023: 151010, 46.5M USD, no
  weight, coverage 98%; Italy 2024 the same; Spain 2013: 1510, 180.5M USD, no weight, coverage 94%. The 1509 lines in
  those years have full weights.
- Measured on HS 1509 only, the pipeline reproduces D9's sample exactly: Italy reported every year, Tunisia-Italy 11
  years (2012-2022), Tunisia-Spain 6 (2013, 2015, 2018, 2020-2022). 2023 world exports with no weight: 12.0% of value
  (D9: 11.7%). So D9's sample was effectively 1509-only.
- Fix 3 (D11) mattered: Spain 2016's main line (150910, 2.74bn USD) has no `netWgt` and an estimated `qty`
  (712.7 kt), so Spain 2016 and 2017 are now "estimated", not "reported".

**Options.** A: gate and headline on HS 1509 only. B: keep 1509 + 1510 as one "olive oils" total.

**Decision: A. Amends D3 and D9.** The weight gate, coverage classes, world share and headline unit values use HS 1509
(olive oil) only. HS 1510 stays in the pull and in raw, and can be shown separately; it never decides a gate year.
Reasoning: the value-capture story is about olive oil (bulk vs bottled); pomace is a different, lower-value product
with patchy weights, and including it threw out good olive-oil years. Under B, the pass sat exactly on the "at least
5 years" line, which D9 tagged `[Guessing]`.

**M1 gate result: PASS.** Tunisia-Italy 11 years, Tunisia-Spain 6 years where both report weight. Tunisia: 2012-2022
reported, 2023 missing (35% coverage, as in D3), 2024 estimated, 2025 no data.

**Consequences / open items.**
- Check whether IOC's published trade totals include pomace oil before the reconciliation (brief §2.3); this decides
  whether the reconciliation compares against 1509 or 1509 + 1510. `[Guessing]` that IOC includes it.
- 153 reporter-years have an HS4/HS6 value gap above 0.5% (all reporters, both flows, 2012-2025). Not blocking;
  revisit in M2 when choosing which level feeds the fact table (D3).
- Still open from D9: whether the importers' weights in the Tunisia 2023 mirror estimate are reported or estimated.
  Needs the bilateral pull (5 requests).

---

## D13 — Audit and mirror check results; breakdown mode is `plus` (decided 2026-11-19)

**Context.** Last checks before M2: the D6 audit and the mirror check left open in D9/D12.

**Audit mode fix. Amends D6.** The first audit run (`run=20261119T093741Z`) sent `breakdownMode=full`: all 9 calls
returned HTTP 400 (not retried, per D5; 10 requests spent). "Full" was our label, not an API value. One live call
confirmed the API value is `plus` (Spain 2023 HS 1509 exports to World: 200, 227 rows, the D6 count). The allowlist
now allows `classic` and `plus`; audit files land under `mode=plus/` so the folder says what was sent. Lesson: the
allowlist only protects against values we did not put on it; an allowlist value must be tested live once.

**Audit results (`run=20261119T102212Z`, 10 of 10 ok; `[Certain]` from the data).** World 2015 and 2023, both flows,
HS4 and HS6, plus bilateral 2023 exports at HS4: 3,784 to 193 keys per slot.
- Every full-breakdown key has exactly one clean total row (C00/0/0): 0 keys without, 0 duplicated.
- Clean total rows equal the classic rows for every key, value and weight (0 mismatches, 0 one-sided keys).
- Breakdown rows add up to the total for every key, in each dimension (customs, transport mode, second partner):
  worst gap 0.008%.
- 2015 behaves like 2023; more reporters publish breakdowns in 2023 (65 of 122 exporters vs 35 of 127).
- Conclusion: classic is exactly the clean total, so D6's "classic by default" holds for every reporter and both
  years tested. No top-up full pull is needed.
- The largest full-breakdown file is 15.92 MB (bilateral HS4 exports), under the 32 MB DuckDB limit we set.

**Mirror check (closes the D9/D12 open item).** Importers' reports of HS 1509 imports from Tunisia, 2023, from the
bilateral classic pull. The pipeline reproduces D3's figures exactly: 77 importers, 954.66M USD, 156.63M kg,
6.10 USD/kg, 73 of 77 with weight covering 99.1% of value.
- By weight class: reported 63 importers, 90.9% of value, 145.75M kg, 5.95 USD/kg; estimated 10 importers (mainly
  France), 8.3%, 7.25 USD/kg; missing 4 (mainly Mexico), 0.9%.
- On reported weights only, the mirror unit value is 5.95 USD/kg, against 6.10 on all value. Applied to Tunisia's
  1,207.6M USD that gives about 203 kt instead of about 198 kt; both are inside D3's 185-205 kt range.
- Conclusion: the Tunisia 2023 fallback rests mostly on reported weights (93% of the mirror weight), so the
  circularity worry in D9 does not apply here. Using it stays a layer-boundary decision for M4/M5; the dashboard must
  still label it an estimate.

**Consequences / open items.**
- Mexico appears to report HS 1509 imports at HS4 only (HS6 1.8M USD vs HS4 8.0M), like Tunisia 2023 in D3.
- Comtrade returns `reporterDesc`/`partnerDesc` as null in bilateral pulls; names come from the reference list.
- The failed audit run stays in raw (D4) and shows as 9 failed calls in the manifest summary; expected.
- Checks are run with `uv run python -m oliveoil.checks [audit|mirror|all]`.

---

## D14 — Trade fact grain is yearly (decided 2026-11-19)

**Context.** The brief (§9) sets `fact_trade_flow` at month grain with a month-level `dim_date`. D1 pulled yearly
data for every reporter and left monthly availability as an open check, which was never run. M3 is overdue.

**Options.** A: yearly grain. B: monthly grain, which needs a new pull, a new weight gate and possibly mixed grain.

**Decision: A. Amends the brief §9 and closes the D1 open item.** Trade facts are at year grain; the time dimension is
a year table, not a month-level `dim_date`.

**Reasoning.** Everything landed and gated in M1 is yearly. Monthly data would cost a re-extract and a re-run of the
gate with no time left for it, and Tunisia returned no monthly rows in the two months probed in D1.

**Consequences.**
- The brief's 12-month rolling average measure is dropped. Year-on-year growth and a 3-year average cover the brief's
  "growth rate" and "average" archetypes (§7.2, §13).
- The year table is built in Power Query or DAX, not dbt (D17).
- 2025 rows are loaded and flagged incomplete (98 reporters vs 119 in 2023, D5/D9).

---

## D15 — Two trade fact tables: world-level and bilateral (decided 2026-11-19)

**Context.** World rows (partner = World) are sums of bilateral rows (D1). One table holding both would double-count
any total that does not filter on partner.

**Options.** A: one fact with partner = World as a row and a flag. B: two fact tables sharing the dimensions.

**Decision: B.** `fact_trade_world` at grain (reporter, commodity, flow, year), 2012-2025; `fact_trade_bilateral` at
grain (reporter, partner, commodity, flow, year), 2023 only. Both share `dim_country`, `dim_commodity`, `dim_flow`
and the year table.

**Reasoning.** Each table has one clean grain, the double count cannot happen by construction, and the model reads as a
star schema with two facts. Under A, every measure would need a partner filter, and one missing filter silently
doubles a number.

**Consequences.**
- The global page time series reads `fact_trade_world`; the 2023 trade map and same-border comparisons (D8) read
  `fact_trade_bilateral`.
- Bilateral partner = World rows are dropped in Power Query, not dbt (D17). A total check on page 1 exposes a
  missed drop at once (bilateral totals would be about double).
- `dim_flow` stays import / export only (D7).

---

## D16 — HS6 lines plus an explicit "not split by grade" line (decided 2026-11-19)

**Context.** D3 kept HS4 and HS6 separate and left which one feeds the fact table to M2. D12 counted reporter-years
with an HS4/HS6 value gap above 0.5%.

**Evidence (`run=20261119T085642Z`, world level, C00/0/0, `[Certain]` from the data).**
- HS 1509: 153 reporter-year-flows have a gap above 0.5%; in every one HS4 is larger than the HS6 sum, never smaller.
  Total gap 1,146M USD, 0.46% of all HS4 value. Tunisia 2023 exports alone are 777.5M (64% of Tunisia's 2023 value,
  about two thirds of all the gap). Next: Brazil imports 2022 (102.6M), Mexico several years (7-79M).
- In no gap case does HS4 carry weight beyond the HS6 lines: the gap is value without weight.
- HS 1510 shows the same pattern: 89 cases, 108.3M USD.

**Options.**
- A. HS4 only: totals right, grades lost.
- B. HS6 only: grades kept, 1.1bn USD lost silently, including two thirds of Tunisia 2023.
- C. Two fact levels (HS4 and HS6). No made-up rows and the gap becomes a DAX measure, but with D15 it means up to four
  fact tables, a doubled measure set, and a grade slicer the HS4 totals cannot respond to, so one page can show
  numbers that disagree.
- D. HS6 lines plus, per reporter-flow-year, one line equal to HS4 minus the HS6 sum, with no weight.

**Decision: D.** Facts load HS6 lines as reported, plus a remainder line where HS4 exceeds the HS6 sum. The remainder
has its own `dim_commodity` member ("1509 not split by grade", and the same for 1510), value only, weight null, and a
flag `is_hs4_remainder`.

**Reasoning.** Every total equals what the country reported at heading level, and grade detail is kept. Grade detail
is needed to answer the obvious attack on the finding (D8): "Italy's unit value is higher because it sells more extra
virgin". The remainder is reported data (heading minus its lines), labelled as a difference, never estimated.
Comtrade itself uses residual members (reporter 490 "Other Asia, nes"). Chosen over C because a dashboard whose
numbers disagree on the same page is the bigger defense risk; C was the closest alternative.

**Consequences.**
- dbt tests: per reporter-flow-year, the fact total equals the HS4 value; the remainder is never negative.
- The unit value measure uses only rows with weight, and blanks partial coverage (D9). Dividing all value by all
  weight would give Tunisia 2023 about 21.5 USD/kg (1,207.6M / 56.1M kg), which is wrong.
- Grade-mix visuals must show the "not split" share next to the grades (Tunisia 2023 grades describe 36% of value).
- A DAX measure "share of value not split by grade" doubles as a data-quality indicator.
- `dim_commodity` maps both HS vintages (pre-2022 150910/150990/151000, HS2022 150920/150930/150940/150990/
  151010/151090) to a grade group that is stable across vintages; the code as reported is kept.
- HS 1510 stays in the facts under its own codes; headline measures filter to HS 1509 (D12).
- Why Tunisia 2023 is reported mostly at HS4 is unknown (`[Guessing]`: heading-level reporting, as in D3).

---

## D17 — Layer boundary: dbt, Power Query, DAX (decided 2026-11-19)

**Context.** The brief grades Power Query work (§7.1, §7.6). If dbt delivers a finished model, those marks are lost.
D6 left the bilateral partner = World drop as an open layer-boundary choice.

**Decision.**
- **dbt** delivers: keys and codes, raw measures (`value_usd`, `net_weight_kg`), a weight status column
  (reported / estimated / missing, D9), the HS4 remainder line (D16), and tests for grain uniqueness, referential
  integrity and the HS4 reconciliation. Output is Parquet.
- **Power Query** does: country display names and region grouping, the `is_eu` and `is_bulk_origin` flags, the year
  table, missing-weight handling, and dropping partner = World rows from the bilateral fact (closes the D6 item).
- **DAX** does: unit value (a ratio, so a measure, never a stored or summed column), growth and average measures, the
  value-capture ratios (D8).

**Reasoning.** dbt keeps what must be right and tested (grain, keys, reconciliation); Power Query gets real, gradeable
cleaning work that a viewer can follow; DAX keeps non-additive ratios where they aggregate correctly.

**Consequences.**
- The partner = World drop in Power Query is a known risk: if skipped, bilateral totals double. A page 1 total check
  catches it.
- Reporter 490 ("Other Asia, nes", Taiwan) needs a display label in Power Query.
- No EU-bloc reporter (code 97) is in the world-level raw data, so EU double counting does not arise on the Comtrade
  side; it remains a concern for IOC data (brief §10.4, M5).
- Each item here is a paragraph for the 5-page doc's layer-boundary section.

---

## D18 — M2 build hardening after code review (decided 2026-11-19)

**Context.** A code review of the M2 dbt project found that dbt was weaker than the M1 code at refusing bad raw data,
plus smaller issues. All were fixed; the marts did not change (same row counts, same Tunisia and mirror figures).

**Decisions.**
- **One build entry point:** `uv run python -m oliveoil.build`. Before dbt runs it (1) verifies every manifest (file
  exists, data hash and row count match: the same check as M1, D5.7), (2) checks that all 60 planned classic requests
  of the world and bilateral plans have a good file, (3) creates `data/marts/`. Any failure stops the build before dbt
  reads a file. A dbt test also fails if a classic request in any manifest has no chosen file.
  Reasoning: a failed or never-pulled HS6 slice would otherwise turn into a full-value "not split by grade" line
  (D16) and pass every test, because totals still reconcile. Both failure modes were shown on a scratch copy.
- **Amends D16.** When a reporter-flow-year has HS4 but no HS6 lines at all, the remainder line is the whole heading
  total, so it carries the HS4 weight and weight status. When HS6 lines exist, the remainder keeps weight null.
  Today no HS4-only case has a weight (0 of 48 world, 0 of 95 bilateral), so no number changes.
- **`dim_country` is built from all known codes** (reference list plus seed, 269 rows), not from the codes the facts
  use, so the fact-to-country relationship tests can fail. World has no iso3 (it is not an ISO 3166 code).
- **HS 2022 1510 labels corrected:** 151010 crude olive pomace oil; 151090 other (refined pomace, blends, other oils of
  1510).
- **Year windows are dbt vars** shared by the fact models and their tests.
- Raw readers parse only the chosen files, not every run.

**Correction to D13 / D3.** The "77 importers" of Tunisian HS 1509 in 2023 include Tunisia itself (it reports imports
from partner 788, with almost no value). Excluding self-trade gives **76 importers**, same 954.66M USD. Self-trade
must be excluded in the mirror measures (Power Query or DAX).

**Open item (not decided).** In 39 world and 73 bilateral cases the HS4 weight is above the HS6 weight sum while
values match (e.g. Spain exports 2014: 1,126M kg vs 887M kg). Left as is: the M1 gate measured coverage at HS6 (D9),
so these years were already counted as partial, and unit value uses only rows with weight. Reported as dbt warnings.

---

## D19 — World unit value and coverage; amends D9 (decided 2026-11-19)

**Context.** D9 classes each reporter x year x flow as reported, estimated, missing or no data. A world total is never
fully covered (2023 exports: 11.7% of world value has no weight), so "partial coverage shows blank" would blank the
world unit value in every year. D9 also keeps estimated weights "out of the headline".

**Decision.**
- **The D9 class is computed in DAX, per reporter-year-flow, on the fly** from the fact rows (coverage on HS6 rows,
  the remainder line counts as value without weight, estimated-line share, remainder share within 0.5%). No new table.
- **World (or any multi-country) unit value** = value of weighted rows / weight, summed only over reporter-years in
  class reported or estimated. It is always shown next to a **coverage card**: share of the value in view that is
  reported, estimated, missing.
- **Amends D9:** "kept out of the headline" means the D8 Tunisia-vs-hubs ratio only. Estimated weights count in the
  world unit value. Reason: excluding them drops 22% of world export value and Spain 2016-2017 (about 40% of world
  exports), so the world unit value would move with the country mix, not with prices.

**Consequences.**
- A single country's unit value stays blank unless its class is reported or estimated (D9 unchanged there).
- D18 note: a remainder line carrying HS4 weight (HS4 only, no HS6) would count as covered here, while the M1 gate
  counted it as missing. 0 such cases today; revisit if one appears.

---

## D20 — Page 1 v1 scope (decided 2026-11-19)

**Context.** The brief's page 1 opens on production concentration, which needs IOC data (M5). M3 must ship now.

**Decision.**
- **Trade-only page 1:** world export value and volume 2012-2025, world unit value with its coverage card (D19), top
  exporters' share of world exports, a 2023 map. Production is added at M5, purely additive.
- **Exports (FOB) for world totals**, not imports (CIF): the two never match, and the IOC reconciliation uses X (D7).
- **Map:** a built-in filled map of 2023 export value by country, plus a "top 20 bilateral flows" bar or matrix that
  carries the page alone if map visuals are blocked. No custom visuals (risk on the examiner's machine).
- **HS 1509 only** on the page, filtered on `dim_commodity.heading` so the "not split" line is included (D12, D16).
- **2025 is shown but greyed and footnoted as incomplete.** Year-on-year growth into 2025 (and generally) is computed
  **like-for-like**: only reporters with value in both years. Reason: 98 reporters in 2025 vs 119 in 2023 would
  otherwise show as a collapse that is partly missing reports.
- **Nominal USD**, no deflation; the doc says so.

---

## D21 — Power Query work in M3; order of the total check (decided 2026-11-19)

**Decision (Power Query, per D17).**
- Load the Parquet marts through a `DataFolder` parameter, so the file refreshes on another machine.
- Bilateral: first a **total check** query (partner = World rows vs the sum over partners, per reporter-flow, including
  self-trade), loaded as a small QA table; **then** drop partner = World rows; **then** drop self-trade
  (reporter = partner, D18). Running the check before the self-trade filter keeps it exact.
- Year table built in Power Query, 2012-2025, with `is_incomplete` (2025).
- Country display labels (e.g. 490 → Taiwan; long Comtrade names shortened), falling back to the reference name.
- `is_eu` flag from a hand list of the 27 member states (Comtrade codes, e.g. France 251).
- **Role-playing partner dimension:** `dim_partner` as a Power Query reference of `dim_country`, so the bilateral fact
  can show exporter and destination names side by side (Power BI allows one active relationship per table pair).
  This adds a table to the Power BI model only; the dbt model is unchanged.
- Deferred to M4: region grouping, `is_bulk_origin`.

---

## D22 — How M3 is built (decided 2026-11-19)

**Decision.** The user builds the `.pbix` in Power BI Desktop. Power Query M and DAX are drafted as text files under
`powerbi/` (versioned), with a step-by-step build guide and expected values computed independently in DuckDB from the
marts, so each visual can be checked against a number. The `.pbix` stays out of git (D10).

---

## D23 — World volume is an implied volume (decided 2026-11-21)

**Context.** Page 1's value and volume chart first plotted the plain sum of the weights that exist. It dips whenever a
large exporter has no usable weight: 2012 shows 1,076 kt against 1,665 kt in 2013, and 2025 comes out heavier than
2024 although value fell. A reader would take that as a data error or a real market move.

**Options.** A: plain weight sum with a caption. B: weight of reporter-years with usable weight only (understates
every year by the missing share). C: implied volume = world export value / world unit value (D19).

**Decision: C.** The volume line is `Implied volume` = all export value in view, priced at the D19 unit value of the
reporter-years with usable weight, and is labelled an estimate. The plain weight sum stays available in the tooltip.

**Reasoning.** It is consistent with D19 (one price, one coverage rule), it does not move with which countries
happen to report weight, and it is the same logic as the Tunisia 2023 mirror estimate (D3, D13), so it is defended
the same way. It assumes the unweighted value trades at the same average price as the weighted value (`[Guessing]`
where coverage is low).

**Consequences.** In years with a large missing share (2012, 2014, 2019, 2025) the implied volume rests on the
price of a narrower set of countries; the coverage card shows how narrow. 2025 stays greyed (D20).

---

## D24 — Page 2 (M4): origin price gap, Tunisia 2023 estimate, roles and regions (decided 2026-11-22)

**Context.** D8 fixed a test for the page-2 headline: the ratio of the Italy (and Spain) export unit value to the Tunisia
export unit value. If the ratio is below about 1.5 in every year, the "large multiple" framing is dropped; if it is 2 or
more in some years, it is kept. D19 keeps estimated weights out of this ratio. The user chose the recommendations below on
2026-11-22.

**Result of the D8 test (reported weights only).** Italy / Tunisia: 1.67 (2012), 1.49, 1.50, 1.51, 1.28, 1.33, 1.52, 1.71,
1.97 (2020), 1.57, 1.39 (2022), and about 1.30 in 2023 with the Tunisia estimate. The ratio is never 2 or more and is often
1.5 or more, so neither threshold is met cleanly. Tunisia 2024 is class "estimated" (UN weights), so it is left out of the
ratio (its 2024 unit value of 9.98 would give 1.06; not used for the headline).

**Decision 1 (framing).** Drop "large multiple". Headline: "Tunisian olive oil sells at a 25 to 50 percent discount to
Italian oil at the border; in the 2023 price spike it was at the low end (about 23 percent, estimate)". Always labelled
"border price gap, not margin".

**Decision 2 (Tunisia 2023).** Use the mirror estimate: what importers paid for Tunisian HS 1509 oil in 2023, lines with
reported weights only. It is 5.95 USD/kg (869.6M USD / 146.0 kt), the same figure as in D13. It is shown as a separate
marker and labelled an estimate.

**Decision 3 (roles).** `trade_role` is a Power Query column of `dim_country`: Bulk origin = Tunisia, Türkiye, Morocco;
Bottling hub = Italy; Producer and hub = Spain (shown separately, because most of its exports are its own oil). An
`is_bulk_origin` flag follows from it. Page 2 compares Tunisia, Italy and Spain only: Greece and Portugal are mostly class
"estimated" and would show broken lines.

**Decision 4 (regions).** `region` is a custom Power Query column of `dim_country` (EU Mediterranean, Other EU, Other
Europe, North Africa, Middle East, North America, Latin America, Asia-Pacific, Rest of world), built from a hand code list
with a fallback (EU member not in the list = Other EU; anything else = Rest of world). It is chosen over UN M49 because it
matches the olive-oil story: Mediterranean producers versus markets.

**Same-border comparison.** Extra virgin (HS 150920), 2023, importers' reports, reported weights only. It uses the six
largest importers of Tunisian extra virgin that report weights for both Tunisian and Italian oil: Spain, USA, Canada,
Brazil, Switzerland and New Zealand. Example, USA: Tunisia 5.71 vs Italy 6.96 USD/kg (18 percent cheaper). Spain bars are
empty where Spain's weight is estimated (USA).

**Consequences.** The D8 measures live in `powerbi/measures.dax` section 9; expected values are in
`powerbi/expected_values.md` (page 2 section). `BUILD_GUIDE` is not extended: page 2 is built directly, now that page 1 is finished.

---

## D25 — M5 scope: IOC data and the Tunisia page (decided 2026-11-24)

**Context.** The brief's M5 is "IOC PDFs → second fact table → Tunisia page". The PDFs are the riskiest part and the data
source is shown to the professor, so a fallback is fixed before the work starts. Nothing is downloaded yet.

**Options (source).** A: PDFs only (as in the brief; slow, risky). B: a ready-made IOC table (faster; existence not confirmed
when decided). C: the table for most years plus a few overlapping PDFs, so the Power Query deduplication is real.

**Decision 1 (source).** C. If the PDFs do not parse cleanly, or do not match the table once published revisions are
allowed for, by midday on 2026-11-24, they are dropped and B alone is used. Last resort if no table exists: a small
Tunisia and world table copied by hand from the PDFs and checked twice, with the PDF and page noted for each number.

**Decision 2 (traceability).** Every IOC row carries its source file name and publication date.

**Decision 3 (years and countries).** Crop years from 2012/13 if the table allows it, otherwise the years obtained cleanly.
All countries in the data are loaded; page 3 shows Tunisia. EU figures are flagged, kept out of country comparisons and
never added to member states (they cover extra-EU trade only).

**Decision 4 (page 3).** Harvest swings, share of kilos vs dollars, buyers, mirror gap, one gauge, one matrix. The gauge
target is chosen after seeing the data. Page 4 and IOC prices are out.

**Decision 5 (presentation).** Speaking notes (`powerbi/PRESENTATION.md`) on 2026-11-24; the 5-page document on its own day.

**Reasoning.** 5-6 crop years (an earlier proposal) are too few for volatility and may miss the crop-year boundary change.

**Consequences.** If the PDFs are dropped there may be no IOC revisions to deduplicate; the bilateral duplicate removal (D21)
still covers the brief's general requirement. Columns, keys and the crop-year handling are decided after the profile, with
the implementation plan.

**Findings from the IOC pages (2026-11-24, headers and pages only, nothing downloaded).** The table exists: `statistics.xlsx`
(dashboard data from 1990/91, published 2025-07) and `HO-W.xls` (world balances, published 2025-12). The IOC page defines the
olive oil crop year as 1 October to 30 September and gives September for TABLE olives. This contradicts the brief's §10.2
boundary change, to be checked in the files. Whether `dim_crop_year` still needs it is open, not decided.

---

## D26 — M5 data model and build plan (approved by the user, decided 2026-11-24)

**Context.** Seven IOC files were profiled (`data/raw/ioc/run=20261124T115703Z`). All 12 PDF tables parse and the country rows
sum to the printed totals, so the PDFs stay (D25 decision 1). All 12 state 1 October to 30 September (2020/21 to 2025/26):
the brief's §10.2 claim for 2022/23 is wrong. Revisions are real: Tunisia production 2022/23 was 180, 180, then 217 (1,000 t);
exports 2024/25 were 310, then 275.

**Decision 1 (data).** Sources are `HO-W.xls` (from 2012/13) and the four PDFs. `statistics.xlsx` and `HO-CE.xls` are not used:
the first mixes the EU with its members (2023/24 production 4,096 instead of 2,589). **Amends D25 decision 3:** no EU member
countries. The EU member rows of `HO-W.xls` (constant 1,250 for Spain) are dropped.

**Decision 2 (model).** `fact_balance`: one row per country and crop year. `dim_crop_year` carries start and end dates and is
not linked to the calendar year table. The pipeline file keeps every published version with its file, date and status.

**Decision 3 (Power Query).** Keep the newest version (on a tie `HO-W.xls` wins, as it is the detailed table), drop EU member
rows, map country names, convert units, flag the EU.

**Decision 4 (DAX).** Volatility, mirror gap %, gauge value and target (the average of the previous 10 harvests). 2025/26 is
an estimate: left out of volatility and gauge, greyed in the matrix.

**Decision 5 (reconciliation).** Comtrade 2023 exports, HS 1509, without intra-EU trade, implied volume, against 3/4 of IOC
2022/23 plus 1/4 of 2023/24 world exports. Tolerance **+/-10%, fixed before computing**. It assumes even monthly trade, and
whether IOC balances include pomace oil is unknown. The result is reported whether it passes or fails.

---

## D27 — M5 results; page 3 approved by the user (2026-11-24)

**Result.** Page 3 (`p3Tunisia`) is built and approved in `olive_oil_trade_v4_page3.pbix`. Its displayed values were checked in Power BI Desktop
against `expected_values.md` and SQL; the share lines were checked by eye only. The user approved the page. `v1` is unchanged.

**Reconciliation (D26 decision 5).** 1,033.4 kt (Comtrade) against 1,073.4 kt (IOC): -3.7%, inside the +/-10% fixed beforehand.

**Kilos share.** Tunisia's 2024 weight (UN-estimated) is left out, as on page 2 (D19). 2023 uses the labelled mirror estimate (D24).

**Sources.** The PDFs passed the D25 test and stay, as revision history. All 500 `fact_balance` rows come from `HO-W.xls`.

**Measures.** Eight unused page 3 measures were removed on the user's decision (38 remain); `Tunisia harvest change %` stays, unused by any
visual. The final file is `olive_oil_trade_v5_page3.pbix`, rebuilt from `v1` with the shorter script.

**Note.** The full `page3_model.tmdl` could not be
re-applied over a model that already has the tables (Power BI's hidden date tables); apply it once, on `v1`.

---

## D28 — Presentation and revision doc replace the 5-page document (decided 2026-11-24)

**Decision.** The user reports that the professor confirmed a presentation can replace the 5-page document (brief §7.4). The
deliverable is an English PowerPoint of about 12 slides. A PDF revision doc is for the user only: what to say, the ETL pipeline
step by step, every measure and visual, likely questions, and what not to claim. The pipeline appears in both; in the
presentation it stays at two slides so that the graded Power Query work keeps its place.

---

**Built (D28, 2026-11-24).** `presentation/olive_oil_presentation.pptx` (12 slides with speaker notes) and
`presentation/revision_guide.pdf` (14 pages). Corrections found while building, applied to `PRESENTATION.md`: estimated world
volume FELL 20.5% in 2022-2024 (it was described as flat), and the discount to Italy is 22 to 49% in 2012-2022, not 25 to 50%
(corrects D24 decision 1). The page 2 ratio chart subtitle was corrected to 22-49%
at the user's request: the final file is now `olive_oil_trade_v6.pbix` (`v5` kept). A French version of the presentation,
`olive_oil_presentation_fr.pptx`, was added.

---

## D29 — M6: orchestration, more dbt tests, lineage docs (decided 2026-11-30)

**Context.** M6 is the brief's "orchestration, dbt tests, lineage docs", not graded (§4). On 2026-11-24 the user chose to do it
for the portfolio, with Dagster as the brief's default (§12). On 2026-11-30 the user left the decisions to me; they are listed
here for review. Nothing graded changed: the `.pbix`, the Power Query files and the measures are untouched, and the rebuilt
marts are identical to the previous ones (row by row, all six files).

**Decision 1 (tool).** Dagster 1.13 with dagster-dbt 0.29 (dbt-core stays 1.12.7). Code in `src/oliveoil/orchestrate/`;
`uv run dagster dev` opens the UI, `uv run dagster job execute -m oliveoil.orchestrate.definitions -j build_pipeline` runs it.

**Decision 2 (no API calls).** Dagster never calls the Comtrade API. The raw folders are external assets: pulls stay a
deliberate `python -m oliveoil.pull` (free quota of 500 calls a day, immutable runs, D4). A sensor, off by default, rebuilds
when a new `run=*` folder lands, which is how re-pulls (revisions) would flow through.

**Decision 3 (graph).** raw (external) → `comtrade_raw_gate` (the D18 build guards, as a step that stops dbt on failure) and
`ioc_balance_versions` (`oliveoil.ioc`) → one Dagster asset per dbt model and seed, every dbt test an asset check →
`powerbi_expected_values` → `dbt_docs_site`; the `.pbix` is an external asset at the end, for lineage only (refresh stays
manual in Power BI Desktop). The dbt models that read raw files directly are wired to the gate in code; a new such model
without wiring stops the definitions from loading.

**Decision 4 (checks beyond dbt).** `powerbi_expected_values` reruns `powerbi/reference/expected.sql` (SQL only, no DAX) and
carries two checks: the D26 reconciliation, blocking, same +/-10% (current result -3.7%, as in D27), and a warning check that
the output still equals `powerbi/expected_values.md`, the numbers every visual was checked against.

**Decision 5 (dbt tests).** Added: grain of `stg_comtrade_manifest` (run, request_key), its keys not null; `stg_comtrade_ok_files`
request keys exist in the manifest; reporter and partner keys of both intermediate models exist in `dim_country`; the IOC
table as a dbt source with grain, not-null and accepted-values tests. `dbt build` now has 118 nodes (was 99): 116 pass, the
same 2 D16 warnings. The two raw pass-through views (`stg_comtrade_*_raw`) stay untested: every raw row as reported, no grain.
The IOC source tests run in the same `dbt build` but Dagster shows them only in the run log (dagster-dbt makes source tests
checks only when a model reads the source; adding a model only for that was rejected).

**Decision 6 (build.py).** `python -m oliveoil.build` now also rebuilds the IOC table before dbt (dbt tests it as a source), so
the plain command and the Dagster job do the same steps. `transform/profiles.yml` reads the warehouse path from
`OLIVEOIL_WAREHOUSE` (default unchanged) because dagster-dbt starts dbt inside `transform/`. `run_expected.py` got two
functions (`run_blocks`, `render`) so Dagster can call it; its output is byte-identical.

**Decision 7 (lineage docs).** `docs/LINEAGE.md`: how to run, what each step does, and a Mermaid diagram generated from the
Dagster definitions (`python -m oliveoil.orchestrate.lineage --write`). The dbt docs are built as one static HTML file in
`data/reports/dbt_docs/` (gitignored, like the other generated reports).

**Tests.** `uv run pytest` (14 tests, about 1 minute, offline): graph wiring, every model tested, diagram up to date, sensor
behaviour, a full run on a temp copy of the raw layer (run succeeds, only the 2 known warnings, all six marts identical to the
ones Power BI reads, reconciliation -3.7%, expected values unchanged, docs written), and a tampered raw file that must stop the
run at the gate before dbt starts. Also run on the real project: the CLI job built 20 of 20 assets, and the UI shows the graph
and the checks.

---

## D30 — The final .pbix is tracked in git (decided 2026-11-30)

**Context.** D10 and the brief (§12) kept every `.pbix` out of git (binary, no useful diff) and named Git LFS as the way in
if it ever had to be tracked. At submission the user asked for the report to be in the repo.

**Decision.** Only the final file, `powerbi/olive oil trade dashboard.pbix` (the `olive_oil_trade_v6.pbix` of D28, renamed by
the user on 2026-11-30), is tracked, with plain git: `.gitignore` keeps
`*.pbix` and adds one exception. The older versions (v1, its four backups, v5) were removed from the folder (Recycle Bin).

**Reasoning.** The file is 0.9 MB, far below GitHub's 100 MB limit, so LFS would add a tool and a quota for no gain.
Tracking only the final version keeps the history small; a new version replaces it in place (same name or a renamed
exception).
