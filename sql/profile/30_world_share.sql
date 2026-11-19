-- D9: all-reporter yearly share of world value by weight class (for headline 2: Tunisia sells volume, others sell price).
-- World value of a reporter-year = value_ref (see 10_coverage.sql). Reporters with no data are not in the table.
select year, flow, class,
       count(*) as reporters,
       round(sum(value_ref) / 1e6, 1) as value_musd,
       round(100 * sum(value_ref) / sum(sum(value_ref)) over (partition by year, flow), 1) as pct_of_world_value,
       any_value(is_incomplete_year) as is_incomplete_year
from coverage
group by year, flow, class
order by flow, year, class;
