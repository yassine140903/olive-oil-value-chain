-- Mirror, HS6 breakdown (cmdCode 1509xx): same importers' reports at the detail level. HS6 codes differ by vintage
-- (D3: 150910 before 2022, 150920/30/40 from 2022, 150990 in both), so each importer's lines depend on its own vintage.
-- Reference numbers (D3) are for HS4; HS6 should add up to HS4 unless some importers did not report detail.

-- 1. Per HS6 code: importers, value, weight, unit value on weighted rows, and importer counts per weight class.
select cmdCode,
       count(*) as importers,
       round(sum(value) / 1e6, 2) as value_musd,
       round(sum(weight_kg) / 1e6, 2) as weight_mkg,
       round(sum(value) filter (where weight_kg is not null) / nullif(sum(weight_kg), 0), 2) as usd_per_kg,
       count(*) filter (where class = 'reported') as n_reported,
       count(*) filter (where class = 'estimated') as n_estimated,
       count(*) filter (where class = 'missing') as n_missing,
       round(100 * sum(value) filter (where class = 'missing') / sum(value), 1) as missing_value_pct
from mirror_rows
where hs = 'hs6'
group by cmdCode
order by cmdCode;

-- 2. By weight class, all HS6 lines together (importer-lines, not importers: one importer can have several lines).
select c.class,
       count(m.reporterCode) as lines,
       round(coalesce(sum(m.value), 0) / 1e6, 2) as value_musd,
       round(100 * coalesce(sum(m.value), 0) / sum(sum(m.value)) over (), 1) as value_share_pct,
       round(coalesce(sum(m.weight_kg), 0) / 1e6, 2) as weight_mkg,
       round(sum(m.value) / nullif(sum(m.weight_kg), 0), 2) as usd_per_kg
from (values ('reported', 1), ('estimated', 2), ('missing', 3)) as c(class, sort_order)
left join mirror_rows m on m.class = c.class and m.hs = 'hs6'
group by c.class, c.sort_order
order by c.sort_order;

-- 3. HS4 against the HS6 sum (total, then the importers where they differ by more than 0.5%).
select
    (select round(sum(value) / 1e6, 2) from mirror_rows where hs = 'hs4' and cmdCode = '1509') as hs4_musd,
    (select round(sum(value) / 1e6, 2) from mirror_rows where hs = 'hs6') as hs6_musd,
    (select count(distinct reporterCode) from mirror_rows where hs = 'hs4' and cmdCode = '1509') as hs4_importers,
    (select count(distinct reporterCode) from mirror_rows where hs = 'hs6') as hs6_importers;

with hs4 as (
    select reporterCode, any_value(reporterDesc) as reporter, sum(value) as value_hs4
    from mirror_rows where hs = 'hs4' and cmdCode = '1509' group by reporterCode
),
hs6 as (
    select reporterCode, any_value(reporterDesc) as reporter, sum(value) as value_hs6
    from mirror_rows where hs = 'hs6' group by reporterCode
)
select coalesce(a.reporterCode, b.reporterCode) as reporterCode, coalesce(a.reporter, b.reporter) as reporter,
       round(coalesce(a.value_hs4, 0) / 1e6, 3) as hs4_musd, round(coalesce(b.value_hs6, 0) / 1e6, 3) as hs6_musd
from hs4 a full outer join hs6 b using (reporterCode)
where abs(coalesce(a.value_hs4, 0) - coalesce(b.value_hs6, 0)) > 0.005 * greatest(coalesce(a.value_hs4, 0), coalesce(b.value_hs6, 0))
order by greatest(coalesce(a.value_hs4, 0), coalesce(b.value_hs6, 0)) desc
limit 20;
