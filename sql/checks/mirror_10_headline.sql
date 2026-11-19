-- Mirror, HS4 rows (cmdCode 1509): importers' reports of olive oil imports from Tunisia, 2023.
-- Reference numbers from D3 (Haiku subagent, rough, 954.66M USD is CIF): 77 reporters, 954.66M USD, 156.63M kg,
-- 6.10 USD/kg, 73 of 77 reporters with weight covering 99.1% of value. Open item from D9: how much of that weight is
-- reported and how much estimated (below).

-- 1. Headline. rows = importers means one HS4 row per importer (no duplicates).
select count(*) as rows,
       count(distinct reporterCode) as importers,
       round(sum(value) / 1e6, 2) as value_musd,
       count(*) filter (where weight_kg is not null) as importers_with_weight,
       round(100 * sum(value) filter (where weight_kg is not null) / sum(value), 1) as weight_covers_pct_of_value,
       round(sum(weight_kg) / 1e6, 2) as weight_mkg,
       round(sum(value) filter (where weight_kg is not null) / sum(weight_kg), 2) as usd_per_kg_weighted_rows,
       round(sum(value) / sum(weight_kg), 2) as usd_per_kg_total_value   -- D3's way: all value over all weight
from mirror_rows
where hs = 'hs4' and cmdCode = '1509';

-- 2. By weight class.
select c.class,
       count(m.reporterCode) as importers,
       round(coalesce(sum(m.value), 0) / 1e6, 2) as value_musd,
       round(100 * coalesce(sum(m.value), 0) / sum(sum(m.value)) over (), 1) as value_share_pct,
       round(coalesce(sum(m.weight_kg), 0) / 1e6, 2) as weight_mkg,
       round(sum(m.value) / nullif(sum(m.weight_kg), 0), 2) as usd_per_kg
from (values ('reported', 1), ('estimated', 2), ('missing', 3)) as c(class, sort_order)
left join mirror_rows m on m.class = c.class and m.hs = 'hs4' and m.cmdCode = '1509'
group by c.class, c.sort_order
order by c.sort_order;

-- 3. Implied unit value (USD/kg) on weights that exist: reported only, and reported + estimated. Value in the ratio
-- is the value of the rows that have a weight, so a missing weight never lowers the price.
select basis,
       count(*) as importers,
       round(sum(value) / 1e6, 2) as value_musd,
       round(sum(weight_kg) / 1e6, 2) as weight_mkg,
       round(sum(value) / sum(weight_kg), 2) as usd_per_kg
from (
    select 'reported only' as basis, * from mirror_rows where hs = 'hs4' and cmdCode = '1509' and class = 'reported'
    union all
    select 'reported + estimated', * from mirror_rows where hs = 'hs4' and cmdCode = '1509' and class in ('reported', 'estimated')
)
group by basis
order by basis desc;

-- 4. Top 15 importers by value.
select reporterCode, reporterDesc,
       round(value / 1e6, 2) as value_musd,
       round(weight_kg / 1e6, 2) as weight_mkg,
       round(value / nullif(weight_kg, 0), 2) as usd_per_kg,
       class
from mirror_rows
where hs = 'hs4' and cmdCode = '1509'
order by value desc
limit 15;
