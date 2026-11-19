-- D9 (scope from D12: HS 1509 olive oil only; 1510 pomace stays in raw): weight coverage per reporter x year x flow, computed on HS6 rows of the World-partner pull.
--
-- value_ref  = the larger of the HS4 value and the HS6 sum. If HS6 lines add up to less than HS4, value exists that
--              no HS6 line shows (Tunisia 2023, D3), so it counts as value without weight.
-- coverage   = share of value_ref carried by HS6 rows that have a weight.
-- class      = reported | estimated | missing. "no_data" is added below for combinations that are absent.
--   missing   : coverage < 99%, or HS6 and HS4 value differ by more than 0.5%
--   estimated : covered, but one estimated line carries more than 10% of value
--   reported  : everything else
create or replace table coverage as
with hs6 as (
    select reporterCode, any_value(reporterDesc) as reporter, year, flow,
           sum(value) as value_hs6,
           sum(value) filter (where weight_kg > 0) as value_hs6_with_weight,
           max(value) filter (where weight_kg > 0 and weight_is_estimated) as biggest_estimated_line
    from weighted_rows
    where level = 'world' and hs = 'hs6' and partnerCode = 0 and cmdCode like '1509%'   -- D12: olive oil only
    group by reporterCode, year, flow
),
hs4 as (
    select reporterCode, any_value(reporterDesc) as reporter, year, flow, sum(value) as value_hs4
    from weighted_rows
    where level = 'world' and hs = 'hs4' and partnerCode = 0 and cmdCode = '1509'        -- D12: olive oil only
    group by reporterCode, year, flow
),
joined as (
    select
        coalesce(h6.reporterCode, h4.reporterCode) as reporterCode,
        coalesce(h6.reporter, h4.reporter) as reporter,
        coalesce(h6.year, h4.year) as year,
        coalesce(h6.flow, h4.flow) as flow,
        coalesce(h4.value_hs4, 0) as value_hs4,
        coalesce(h6.value_hs6, 0) as value_hs6,
        coalesce(h6.value_hs6_with_weight, 0) as value_hs6_with_weight,
        coalesce(h6.biggest_estimated_line, 0) as biggest_estimated_line
    from hs6 h6 full outer join hs4 h4
      on h6.reporterCode = h4.reporterCode and h6.year = h4.year and h6.flow = h4.flow
),
measured as (
    select *,
        greatest(value_hs4, value_hs6) as value_ref,
        value_hs6_with_weight / nullif(greatest(value_hs4, value_hs6), 0) as coverage,
        abs(value_hs6 - value_hs4) / nullif(greatest(value_hs4, value_hs6), 0) as hs4_hs6_gap,
        biggest_estimated_line / nullif(greatest(value_hs4, value_hs6), 0) as biggest_estimated_share
    from joined
)
select *,
    case
        when coalesce(coverage, 0) < 0.99 or coalesce(hs4_hs6_gap, 0) > 0.005 then 'missing'
        when biggest_estimated_share > 0.10 then 'estimated'
        else 'reported'
    end as class,
    year >= 2025 as is_incomplete_year           -- D9: 2025 is labelled incomplete, never part of pass/fail
from measured;

-- The five chart reporters, every year and flow. A combination with no rows at all is "no_data", not 0% coverage.
with grid as (
    select r.code as reporterCode, r.name as reporter, y.year, f.flow
    from (values (788, 'Tunisia'), (380, 'Italy'), (724, 'Spain'), (300, 'Greece'), (620, 'Portugal')) as r(code, name)
    cross join (select unnest(range(2012, 2026)) as year) y
    cross join (values ('X'), ('M')) as f(flow)
)
select g.reporter, g.flow, g.year,
       coalesce(c.class, 'no_data') as class,
       round(c.coverage, 3) as coverage,
       round(c.value_ref / 1e6, 1) as value_musd
from grid g
left join coverage c on c.reporterCode = g.reporterCode and c.year = g.year and c.flow = g.flow
order by g.reporter, g.flow, g.year;
