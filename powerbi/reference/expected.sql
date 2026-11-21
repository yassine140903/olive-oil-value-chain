-- Expected values for the M3 Power BI page 1, computed in DuckDB straight from the Parquet marts.
-- Independent of the DAX in powerbi/measures.dax: it re-implements D9/D19/D20 in SQL so the two can be compared.
-- Run from the repo root:  uv run python powerbi/reference/run_expected.py   (prints markdown, writes powerbi/expected_values.md)
-- Each block starts with a line "-- @name: title"; the runner executes it and shows the last SELECT of the block.
-- Scope = what the page shows: HS heading 1509 (dim_commodity.heading, so the "not split" line 1509R is in), flow X.
-- Values in USD, weights in kg; the markdown scales them to millions / kilotonnes.

-- @setup: views over the marts (no output)
create or replace temp view fw   as select * from read_parquet('data/marts/fact_trade_world.parquet');
create or replace temp view fb   as select * from read_parquet('data/marts/fact_trade_bilateral.parquet');
create or replace temp view dcty as select * from read_parquet('data/marts/dim_country.parquet');
create or replace temp view dcom as select * from read_parquet('data/marts/dim_commodity.parquet');

-- Display labels used by the Power Query dim_country query (powerbi/queries/dim_country.pq). Keep the two lists identical.
create or replace temp table label_override as
select * from (values
    (490, 'Taiwan'), (842, 'United States'), (410, 'South Korea'), (643, 'Russia'), (784, 'UAE'),
    (344, 'Hong Kong'), (275, 'Palestine'), (214, 'Dominican Republic'), (446, 'Macao'), (498, 'Moldova'),
    (834, 'Tanzania'), (408, 'North Korea'), (418, 'Laos'), (180, 'DR Congo'), (68, 'Bolivia')
) as t(code, display_label);
create or replace temp view country_label as
select c.code, coalesce(o.display_label, c.name) as display_label
from dcty c left join label_override o using (code);

-- D9 class per reporter x year x flow on HS 1509 lines (HS6 lines plus the 1509R remainder line).
--   coverage        = value of lines with weight / value of all lines (the remainder line is value without weight)
--   remainder share = remainder value / all lines
--   biggest estimated line share = largest single estimated line with weight / all lines   (D9: "no estimated line carries more than 10%")
--   missing   : coverage < 99% OR remainder share > 0.5%
--   estimated : not missing, but one estimated line carries more than 10%
--   reported  : the rest.   "no data" = no rows at all (not in this table).
create or replace temp table cls as
with l as (
    select f.* from fw f join dcom c using (commodity_code) where c.heading = '1509'
),
k as (
    select reporter_code, year, flow_code,
           count(*)                                                         as n_lines,
           sum(value_usd)                                                   as total_value,
           coalesce(sum(value_usd) filter (where net_weight_kg > 0), 0)     as weighted_value,
           coalesce(sum(net_weight_kg), 0)                                  as weight_kg,
           coalesce(sum(value_usd) filter (where is_hs4_remainder), 0)      as remainder_value,
           coalesce(max(value_usd) filter (where weight_status = 'estimated' and net_weight_kg > 0), 0) as biggest_est_line
    from l group by all
)
select *,
       weighted_value / nullif(total_value, 0)   as coverage,
       remainder_value / nullif(total_value, 0)  as remainder_share,
       biggest_est_line / nullif(total_value, 0) as biggest_est_share,
       case
           when coalesce(weighted_value / nullif(total_value, 0), 0) < 0.99
             or coalesce(remainder_value / nullif(total_value, 0), 0) > 0.005 then 'missing'
           when coalesce(biggest_est_line / nullif(total_value, 0), 0) > 0.10 then 'estimated'
           else 'reported'
       end as class
from k;

-- @world_exports: World exports HS 1509 per year (card "World export value" and the value / volume chart)
--   weight_kg         = plain sum of the weights that exist ([Weight kg]); dips when a big exporter has no usable weight.
--   implied_volume_kg = world export value (all reporters in view) / world unit value of D19 (reporter-years in class
--                       reported or estimated). Recomputed here from the class table, not from the DAX measures. An estimate.
with y as (
    select year,
           sum(total_value)  as value_usd,
           sum(weight_kg)    as weight_kg,
           count(*)          as reporters,
           sum(weighted_value) filter (where class in ('reported','estimated'))
             / nullif(sum(weight_kg) filter (where class in ('reported','estimated')), 0) as uv_usd_per_kg
    from cls where flow_code = 'X' group by year
)
select year,
       value_usd,
       weight_kg,
       value_usd / nullif(uv_usd_per_kg, 0) as implied_volume_kg,
       reporters
from y order by year;

-- @world_uv: World unit value (D19) and coverage cards, exports HS 1509
--   unit value = value of weighted lines / weight, over reporter-years in class reported or estimated only.
select year,
       sum(weighted_value) filter (where class in ('reported','estimated')) as usable_value_usd,
       sum(weight_kg)      filter (where class in ('reported','estimated')) as usable_weight_kg,
       sum(weighted_value) filter (where class in ('reported','estimated'))
         / nullif(sum(weight_kg) filter (where class in ('reported','estimated')), 0) as world_uv_usd_per_kg,
       sum(total_value) filter (where class = 'reported')  / sum(total_value) as pct_value_reported,
       sum(total_value) filter (where class = 'estimated') / sum(total_value) as pct_value_estimated,
       sum(total_value) filter (where class = 'missing')   / sum(total_value) as pct_value_missing,
       count(*) filter (where class = 'reported')  as n_reported,
       count(*) filter (where class = 'estimated') as n_estimated,
       count(*) filter (where class = 'missing')   as n_missing
from cls where flow_code = 'X' group by year order by year;

-- @world_uv_reported_only: Same unit value counting only class reported (for comparison with D19's decision)
select year,
       sum(weighted_value) filter (where class = 'reported') / nullif(sum(weight_kg) filter (where class = 'reported'), 0) as uv_reported_only_usd_per_kg
from cls where flow_code = 'X' group by year order by year;

-- @yoy: Year-on-year growth of world export value, like-for-like (reporters with value in both years) vs plain
with v as (select year, reporter_code, total_value as value from cls where flow_code = 'X' and total_value > 0)
select a.year,
       sum(a.value)                                          as value_all,
       count(*)                                              as reporters,
       (select sum(value) from v where year = a.year - 1)    as prev_value_all,
       (select count(*) from v where year = a.year - 1)      as prev_reporters,
       count(b.reporter_code)                                as common_reporters,
       sum(a.value) filter (where b.reporter_code is not null) as cur_common,
       sum(b.value)                                          as prev_common,
       sum(a.value) filter (where b.reporter_code is not null) / nullif(sum(b.value), 0) - 1 as yoy_like_for_like,
       sum(a.value) / nullif((select sum(value) from v where year = a.year - 1), 0) - 1     as yoy_plain
from v a left join v b on b.reporter_code = a.reporter_code and b.year = a.year - 1
group by a.year order by a.year;

-- @avg3: 3-year trailing average of world export value ([Value 3y avg]); needs all 3 years
with y as (select year, sum(total_value) as value from cls where flow_code = 'X' group by year)
select year, value, case when count(*) over w = 3 then avg(value) over w end as avg_3y
from y window w as (order by year rows between 2 preceding and current row) order by year;

-- @top10_2023: Top 10 exporters HS 1509, 2023, share of world exports
with t as (
    select reporter_code, total_value as value from cls where flow_code = 'X' and year = 2023
)
select row_number() over (order by value desc) as rank, l.display_label, t.reporter_code, t.value as value_usd,
       t.value / sum(t.value) over () as share_of_world,
       sum(t.value) over (order by t.value desc rows between unbounded preceding and current row) / sum(t.value) over () as cumulative_share
from t join country_label l on l.code = t.reporter_code
qualify rank <= 10 order by rank;

-- @top10_total: Top 10 exporters combined share, 2023 (card "Top 10 exporters share")
with t as (select reporter_code, total_value as value from cls where flow_code = 'X' and year = 2023),
r as (select value, row_number() over (order by value desc) as rank from t)
select sum(value) filter (where rank <= 10) as top10_value_usd, sum(value) as world_value_usd,
       sum(value) filter (where rank <= 10) / sum(value) as top10_share from r;

-- @top10_all_years: Top 10 share of world exports, every year (does the concentration move?)
with t as (select year, total_value as value, row_number() over (partition by year order by total_value desc) as rank
           from cls where flow_code = 'X')
select year, sum(value) filter (where rank <= 10) / sum(value) as top10_share from t group by year order by year;

-- @check_totals: check_bilateral_totals (D21): partner = World row vs sum over partners (self-trade included), per reporter x flow x heading x year
create or replace temp table chk as
select reporter_code, flow_code, left(commodity_code, 4) as heading, year,
       sum(value_usd) filter (where partner_code = 0)  as world_value_usd,
       sum(value_usd) filter (where partner_code <> 0) as partner_sum_usd,
       count(*) filter (where partner_code = 0)        as world_rows,
       count(*) filter (where partner_code <> 0)       as partner_rows
from fb group by all;
select count(*) as checks,
       count(*) filter (where world_value_usd is null or partner_sum_usd is null) as one_side_missing,
       count(*) filter (where abs(coalesce(world_value_usd,0) - coalesce(partner_sum_usd,0)) > 1) as rows_out_of_tolerance,
       max(abs(coalesce(world_value_usd,0) - coalesce(partner_sum_usd,0))) as max_abs_difference_dollars,
       sum(world_value_usd) as sum_world_usd, sum(partner_sum_usd) as sum_partners_usd
from chk;

-- @bilateral_rows: Bilateral row counts through the two drops (D21 order: World first, then self-trade)
select count(*) as rows_loaded,
       count(*) filter (where partner_code = 0) as world_rows_dropped_step_1,
       count(*) filter (where partner_code <> 0 and partner_code = reporter_code) as self_trade_rows_dropped_step_2,
       count(*) filter (where partner_code <> 0 and partner_code <> reporter_code) as rows_kept,
       sum(value_usd) filter (where partner_code <> 0 and partner_code = reporter_code) as self_trade_value_usd,
       sum(value_usd) filter (where partner_code <> 0 and partner_code <> reporter_code) as value_kept_usd,
       sum(value_usd) filter (where partner_code = 0) as world_value_dropped_usd
from fb;

-- @bilateral_vs_world: Bilateral total after drops vs world fact total, 2023 ([Bilateral vs world total]); about 100% when the World drop worked, about 200% when it was missed
select w.flow_code, w.heading, w.value_usd as world_fact_usd, b.value_usd as bilateral_after_drops_usd, b.value_usd / w.value_usd as ratio,
       b.value_usd_if_world_kept / w.value_usd as ratio_if_world_drop_forgotten
from (select flow_code, c.heading, sum(value_usd) as value_usd from fw f join dcom c using (commodity_code) where year = 2023 group by all) w
join (select flow_code, c.heading,
             sum(value_usd) filter (where partner_code <> 0 and partner_code <> reporter_code) as value_usd,
             sum(value_usd) filter (where partner_code <> reporter_code) as value_usd_if_world_kept
      from fb f join dcom c using (commodity_code) group by all) b using (flow_code, heading)
order by flow_code, heading;

-- @top20_flows: Top 20 bilateral export flows HS 1509, 2023 (reporter -> partner), after dropping World and self-trade
with f as (
    select reporter_code, partner_code, sum(value_usd) as value_usd, sum(net_weight_kg) as weight_kg
    from fb join dcom c using (commodity_code)
    where c.heading = '1509' and flow_code = 'X' and year = 2023
      and partner_code <> 0 and partner_code <> reporter_code
    group by all
)
select row_number() over (order by value_usd desc) as rank, r.display_label as exporter, p.display_label as destination,
       f.reporter_code, f.partner_code, f.value_usd,
       f.value_usd / sum(f.value_usd) over () as share_of_all_bilateral_exports
from f join country_label r on r.code = f.reporter_code join country_label p on p.code = f.partner_code
qualify rank <= 20 order by rank;

-- @top20_sum: Top 20 flows combined
with f as (
    select reporter_code, partner_code, sum(value_usd) as value_usd
    from fb join dcom c using (commodity_code)
    where c.heading = '1509' and flow_code = 'X' and year = 2023 and partner_code <> 0 and partner_code <> reporter_code
    group by all
), r as (select value_usd, row_number() over (order by value_usd desc) as rank from f)
select sum(value_usd) filter (where rank <= 20) as top20_value_usd, sum(value_usd) as all_flows_usd,
       sum(value_usd) filter (where rank <= 20) / sum(value_usd) as top20_share, count(*) as flows from r;

-- @gate_cross_check: Sanity check of the class logic against DECISIONS D12 (exports, HS 1509)
--   D12: Tunisia-Italy 11 years both reported (2012-2022); Tunisia-Spain 6 (2013, 2015, 2018, 2020-2022);
--   Tunisia 2023 missing at 35% coverage; 2024 estimated; 2025 no data; 2023 world exports without weight about 12.0% of value.
select
  (select count(*) from cls t join cls i using (year, flow_code) where t.reporter_code = 788 and i.reporter_code = 380 and t.flow_code = 'X' and t.class = 'reported' and i.class = 'reported') as tunisia_italy_years,
  (select count(*) from cls t join cls s using (year, flow_code) where t.reporter_code = 788 and s.reporter_code = 724 and t.flow_code = 'X' and t.class = 'reported' and s.class = 'reported') as tunisia_spain_years,
  (select string_agg(cast(t.year as varchar), ',' order by t.year) from cls t join cls s using (year, flow_code) where t.reporter_code = 788 and s.reporter_code = 724 and t.flow_code = 'X' and t.class = 'reported' and s.class = 'reported') as tunisia_spain_year_list,
  (select class || ' ' || round(coverage, 3) from cls where reporter_code = 788 and year = 2023 and flow_code = 'X') as tunisia_2023,
  (select class from cls where reporter_code = 788 and year = 2024 and flow_code = 'X') as tunisia_2024,
  (select count(*) from cls where reporter_code = 788 and year = 2025 and flow_code = 'X') as tunisia_2025_rows,
  (select 1 - sum(weighted_value) / sum(total_value) from cls where year = 2023 and flow_code = 'X') as world_2023_value_share_without_weight_lines,
  (select sum(total_value) filter (where class = 'missing') / sum(total_value) from cls where year = 2023 and flow_code = 'X') as world_2023_value_share_class_missing;

-- @class_chart_reporters: D9 class of the five chart reporters by year (exports), to eyeball against the class matrix
select l.display_label as reporter, c.year, c.class, round(c.coverage, 3) as coverage, round(c.total_value / 1e6, 1) as value_in_millions,
       round(case when c.class in ('reported','estimated') then c.weighted_value / c.weight_kg end, 2) as uv_usd_per_kg
from cls c join country_label l on l.code = c.reporter_code
where c.flow_code = 'X' and c.reporter_code in (788, 380, 724, 300, 620)
order by c.reporter_code, c.year;

-- @tunisia_2023_single: single-country context for Tunisia 2023 (class missing, so the unit value is blank in DAX)
select class, coverage, total_value as total_value_usd, weighted_value as weighted_value_usd, weight_kg, remainder_share from cls where reporter_code = 788 and year = 2023 and flow_code = 'X';

-- @reporters_per_year: Number of reporters with HS 1509 export value (footnote about 2025)
select year, count(*) as reporters from cls where flow_code = 'X' and total_value > 0 group by year order by year;
