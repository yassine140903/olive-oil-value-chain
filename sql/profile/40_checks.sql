-- Data-quality checks around the gate: reconciliation (D3), reporter coverage (D5.5), manifest summary.

-- D3: reporter-years where HS4 and the HS6 sum differ by more than 0.5% (Tunisia 2023 is the known case).
select reporter, year, flow,
       round(value_hs4 / 1e6, 2) as hs4_musd, round(value_hs6 / 1e6, 2) as hs6_musd,
       round(100 * hs4_hs6_gap, 1) as gap_pct
from coverage
where hs4_hs6_gap > 0.005
order by year, flow, value_ref desc;

-- D5.5: reporters present per year (World, HS4). Coverage is information, not a pass/fail rule.
select year, flow, count(distinct reporterCode) as reporters
from weighted_rows
where level = 'world' and hs = 'hs4' and partnerCode = 0
group by year, flow
order by flow, year;

-- Manifest summary per run: calls by outcome. Zero-row answers are "no data" (D5.4), failures need a top-up run.
-- Review fix 9: an at-cap parent line was split afterwards, so it is not a failure (its own column).
select run,
       count(*) as calls,
       count(*) filter (where ok and rows > 0) as ok_with_rows,
       count(*) filter (where ok and rows = 0 and purpose = 'plan') as ok_empty,
       count(*) filter (where not ok and not coalesce(at_cap, false)) as failed,
       count(*) filter (where at_cap) as at_cap,
       count(*) filter (where len(warnings) > 0) as with_warnings
from manifest
group by run
order by run;

-- The failed calls themselves (same filter).
select run, request_key, status, error
from manifest
where not ok and not coalesce(at_cap, false)
order by run, request_key;
