-- D9 pairwise gate: the headline is a ratio of two unit values, so both countries must be Reported in the same year.
-- Pass if Tunisia-Italy and Tunisia-Spain each have at least 5 such years (exports, 2012-2024, 2025 excluded).
-- The "at least 5" is a guess (D9 caveats).
with reported as (
    select reporterCode, year from coverage
    where flow = 'X' and class = 'reported' and not is_incomplete_year
),
pairs as (
    select 'Tunisia-Italy' as pair, t.year from reported t join reported o on o.year = t.year
    where t.reporterCode = 788 and o.reporterCode = 380
    union all
    select 'Tunisia-Spain', t.year from reported t join reported o on o.year = t.year
    where t.reporterCode = 788 and o.reporterCode = 724
),
pair_names as (select unnest(['Tunisia-Italy', 'Tunisia-Spain']) as pair)
select n.pair,
       count(p.year) as years_both_reported,
       list(p.year order by p.year) filter (where p.year is not null) as years,
       count(p.year) >= 5 as passes_gate
from pair_names n left join pairs p using (pair)
group by n.pair
order by n.pair;
