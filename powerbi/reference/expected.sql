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

-- =====================================================================================================================
-- PAGE 2 (M4, D8 / D19 / D24): where the money is captured. Same method as above: independent of the DAX in measures.dax
-- section 9. Everything below reuses the class table `cls` (D9 class per reporter x year x flow on HS 1509).
-- =====================================================================================================================

-- @p2_setup: page-2 helper tables (region map, trade roles, mirror unit value; no output)
-- Regions and roles of powerbi/queries/dim_country.pq (D24). Keep identical to dim_country.pq.
create or replace temp table region_map as
select * from (values
    (724, 'EU Mediterranean'), (380, 'EU Mediterranean'), (300, 'EU Mediterranean'), (620, 'EU Mediterranean'),
    (251, 'EU Mediterranean'), (191, 'EU Mediterranean'), (196, 'EU Mediterranean'), (470, 'EU Mediterranean'),
    (705, 'EU Mediterranean'),
    (788, 'North Africa'), (504, 'North Africa'), (12, 'North Africa'), (818, 'North Africa'), (434, 'North Africa'),
    (792, 'Middle East'), (760, 'Middle East'), (422, 'Middle East'), (400, 'Middle East'), (376, 'Middle East'),
    (275, 'Middle East'), (682, 'Middle East'), (784, 'Middle East'), (368, 'Middle East'), (364, 'Middle East'),
    (414, 'Middle East'), (634, 'Middle East'), (512, 'Middle East'), (48, 'Middle East'), (887, 'Middle East'),
    (842, 'North America'), (124, 'North America'), (484, 'North America'),
    (76, 'Latin America'), (32, 'Latin America'), (152, 'Latin America'), (170, 'Latin America'), (604, 'Latin America'),
    (858, 'Latin America'), (218, 'Latin America'), (862, 'Latin America'), (600, 'Latin America'), (68, 'Latin America'),
    (188, 'Latin America'), (591, 'Latin America'), (320, 'Latin America'), (214, 'Latin America'), (192, 'Latin America'),
    (222, 'Latin America'), (340, 'Latin America'), (558, 'Latin America'),
    (156, 'Asia-Pacific'), (392, 'Asia-Pacific'), (410, 'Asia-Pacific'), (699, 'Asia-Pacific'), (36, 'Asia-Pacific'),
    (554, 'Asia-Pacific'), (490, 'Asia-Pacific'), (344, 'Asia-Pacific'), (702, 'Asia-Pacific'), (458, 'Asia-Pacific'),
    (764, 'Asia-Pacific'), (360, 'Asia-Pacific'), (608, 'Asia-Pacific'), (704, 'Asia-Pacific'),
    (826, 'Other Europe'), (757, 'Other Europe'), (579, 'Other Europe'), (643, 'Other Europe'), (804, 'Other Europe'),
    (8, 'Other Europe'), (688, 'Other Europe'), (499, 'Other Europe'), (70, 'Other Europe'), (807, 'Other Europe'),
    (352, 'Other Europe')
) as t(code, region_name);
-- EU27 by Comtrade code, as in dim_country.pq (Eu27Codes).
create or replace temp table eu27 as
select unnest([40, 56, 100, 191, 196, 203, 208, 233, 246, 251, 276, 300, 348, 372, 380, 428, 440, 442, 470, 528, 616, 620, 642, 703, 705, 724, 752]) as code;
-- region: the map first; else EU member = Other EU; else Rest of world.  trade_role: static by code.
create or replace temp view country_p2 as
select c.code, l.display_label,
       coalesce(m.region_name, case when e.code is not null then 'Other EU' else 'Rest of world' end) as region,
       case when c.code in (788, 792, 504) then 'Bulk origin'
            when c.code = 380 then 'Bottling hub'
            when c.code = 724 then 'Producer and hub'
            else 'Other' end as trade_role
from dcty c
join country_label l on l.code = c.code
left join region_map m on m.code = c.code
left join eu27 e on e.code = c.code;
-- Mirror unit value (D13): what importers paid for oil FROM the origin, importers own reports, flow M, HS 1509,
-- lines with a reported weight only. One row per origin and year.
create or replace temp table mirror as
select partner_code as origin_code, year,
       sum(value_usd) as value_usd, sum(net_weight_kg) as weight_kg,
       sum(value_usd) / nullif(sum(net_weight_kg), 0) as mirror_uv_usd_per_kg
from fb join dcom c using (commodity_code)
where c.heading = '1509' and flow_code = 'M' and weight_status = 'reported' and net_weight_kg > 0
group by all;
-- D8 export unit value per reporter x year: own unit value when class is reported; else the mirror estimate where it exists
-- and the exporter has export value that year; else null.
create or replace temp table d8uv as
select k.reporter_code, k.year, k.class,
       case when k.class = 'reported' then k.weighted_value / nullif(k.weight_kg, 0)
            when k.total_value > 0 then m.mirror_uv_usd_per_kg end as d8_uv,
       case when k.class = 'reported' then 'reported by the exporter'
            when k.total_value > 0 and m.mirror_uv_usd_per_kg is not null then 'estimate: what importers paid (mirror)'
            when k.class = 'estimated' then 'left out: UN-estimated weight (D19)'
            else 'no usable weight' end as source
from cls k left join mirror m on m.origin_code = k.reporter_code and m.year = k.year
where k.flow_code = 'X';

-- @p2_price_gap: P2 price chart and discount: Tunisia, Italy, Spain export unit value (D8) and the Tunisia gap, 2012-2025
--   Tunisia / Italy / Spain unit value = [Tunisia export price] etc. A reporter-year that is not class reported uses the mirror estimate
--   (2023 only); estimated-class years (e.g. Tunisia 2024) stay blank. The `italy_over_tunisia` column is the D8 test statistic.
with y as (select unnest(range(2012, 2026)) as year)
select y.year,
       t.d8_uv as tunisia_uv_per_kg,
       i.d8_uv as italy_uv_per_kg,
       s.d8_uv as spain_uv_per_kg,
       coalesce(t.source, 'no usable weight') as tunisia_source,
       coalesce(i.class, 'no data') as italy_class,
       coalesce(s.class, 'no data') as spain_class,
       i.d8_uv / nullif(t.d8_uv, 0) as italy_over_tunisia,
       s.d8_uv / nullif(t.d8_uv, 0) as spain_over_tunisia,
       case when t.d8_uv is not null and i.d8_uv is not null then 1 - t.d8_uv / i.d8_uv end as tunisia_discount_vs_italy_pct,
       case when t.d8_uv is not null and s.d8_uv is not null then 1 - t.d8_uv / s.d8_uv end as tunisia_discount_vs_spain_pct
from y
left join d8uv t on t.year = y.year and t.reporter_code = 788
left join d8uv i on i.year = y.year and i.reporter_code = 380
left join d8uv s on s.year = y.year and s.reporter_code = 724
order by y.year;

-- @p2_tunisia_mirror: Tunisia 2023 mirror estimate (D24 decision 2), HS 1509, importers reports, reported weights only
select year, value_usd, weight_kg, mirror_uv_usd_per_kg from mirror where origin_code = 788 order by year;

-- @p2_same_border: P2 same-border comparison, 2023, HS 150920 (extra virgin), importers own reports, reported-weight lines only
--   unit value by origin Tunisia 788 / Italy 380 / Spain 724 at each importer; blank where that origin has no reported-weight line.
--   `discount_vs_italy_pct` = [Same-border discount vs Italy] = 1 - UV(Tunisia) / UV(Italy).
with imp as (select * from (values (724, 'Spain'), (842, 'USA'), (124, 'Canada'), (76, 'Brazil'), (757, 'Switzerland'), (554, 'New Zealand')) as t(importer_code, importer)),
u as (
    select reporter_code, partner_code,
           sum(value_usd) / nullif(sum(net_weight_kg), 0) as uv
    from fb
    where commodity_code = '150920' and flow_code = 'M' and year = 2023
      and weight_status = 'reported' and net_weight_kg > 0 and partner_code in (788, 380, 724)
    group by all
)
select imp.importer_code, imp.importer,
       max(u.uv) filter (where u.partner_code = 788) as tunisia_uv_per_kg,
       max(u.uv) filter (where u.partner_code = 380) as italy_uv_per_kg,
       max(u.uv) filter (where u.partner_code = 724) as spain_uv_per_kg,
       1 - max(u.uv) filter (where u.partner_code = 788) / nullif(max(u.uv) filter (where u.partner_code = 380), 0) as discount_vs_italy_pct
from imp left join u on u.reporter_code = imp.importer_code
group by imp.importer_code, imp.importer order by imp.importer_code = 724 desc, imp.importer_code = 842 desc, imp.importer;

-- @p2_same_border_importers: check of the importer list: largest importers of Tunisian HS 150920 in 2023 (all weight statuses), with the weight status of the Tunisian, Italian and Spanish lines
select row_number() over (order by sum(value_usd) filter (where partner_code = 788) desc) as rank,
       l.display_label as importer, reporter_code,
       sum(value_usd) filter (where partner_code = 788) as tunisia_value_usd,
       max(weight_status) filter (where partner_code = 788) as tunisia_status,
       max(weight_status) filter (where partner_code = 380) as italy_status,
       max(weight_status) filter (where partner_code = 724) as spain_status
from fb join country_label l on l.code = reporter_code
where commodity_code = '150920' and flow_code = 'M' and year = 2023 and partner_code in (788, 380, 724)
group by reporter_code, l.display_label
having sum(value_usd) filter (where partner_code = 788) is not null
qualify rank <= 12 order by rank;

-- @p2_regions: P2 Tunisia destinations by region, 2023, HS 1509, exports (bilateral, partner World and self-trade dropped)
--   `value_usd` = [Bilateral value USD] by region of the destination; `share_of_tunisia_exports` = share of the exporter's exports measure.
with f as (
    select p.region, sum(b.value_usd) as value_usd
    from fb b join dcom c using (commodity_code) join country_p2 p on p.code = b.partner_code
    where c.heading = '1509' and b.reporter_code = 788 and b.flow_code = 'X' and b.year = 2023
      and b.partner_code <> 0 and b.partner_code <> 788
    group by all
)
select region, value_usd, value_usd / sum(value_usd) over () as share_of_tunisia_exports from f
union all
select 'Total', sum(value_usd), 1.0 from f
order by value_usd desc;

-- @p2_roles_2023: P2 export unit value by trade role, 2023, HS 1509, exports
--   group unit value (D19) = value of weighted lines / weight over reporter-years in class reported or estimated. Tunisia 2023 is class
--   missing, so it is not in the Bulk origin group here; see the mirror table above for its own price.
select p.trade_role,
       count(*) as reporters,
       count(*) filter (where k.class in ('reported','estimated')) as reporters_used,
       sum(k.total_value) as value_usd,
       sum(k.weighted_value) filter (where k.class in ('reported','estimated'))
         / nullif(sum(k.weight_kg) filter (where k.class in ('reported','estimated')), 0) as uv_usd_per_kg
from cls k join country_p2 p on p.code = k.reporter_code
where k.flow_code = 'X' and k.year = 2023
group by p.trade_role order by p.trade_role;
