-- Audit check 2 (D6): the plus clean-total row must equal the classic row of the same key (value and netWgt, within
-- 0.01%). Classic = world files for level=world slots, bilateral file for level=bilateral slots. Only classic keys
-- inside a landed plus slot are looked at. Information only.
create or replace view audit_compare as
with slots as (select distinct level, hs, flow, year from audit_keys),
classic as (
    select c.* from audit_classic_keys c join slots using (level, hs, flow, year)
)
select
    coalesce(p.level, c.level) as level, coalesce(p.hs, c.hs) as hs,
    coalesce(p.flow, c.flow) as flow, coalesce(p.year, c.year) as year,
    coalesce(p.reporterCode, c.reporterCode) as reporterCode,
    coalesce(p.partnerCode, c.partnerCode) as partnerCode,
    coalesce(p.cmdCode, c.cmdCode) as cmdCode,
    p.total_value as plus_value, c.value as classic_value,
    p.total_wgt as plus_wgt, c.wgt as classic_wgt,
    rel_gap(p.total_value, c.value) as value_gap,
    rel_gap(p.total_wgt, c.wgt) as wgt_gap,
    case
        when p.reporterCode is null then 'classic_only'
        when c.reporterCode is null and p.total_rows > 0 then 'plus_only'
        when c.reporterCode is null then 'plus_only_no_total'
        when p.total_rows = 0 then 'plus_has_no_total'
        when rel_gap(p.total_value, c.value) > 0.0001 and rel_gap(p.total_wgt, c.wgt) > 0.0001 then 'value_and_weight_differ'
        when rel_gap(p.total_value, c.value) > 0.0001 then 'value_differs'
        when rel_gap(p.total_wgt, c.wgt) > 0.0001 then 'weight_differs'
        else 'match'
    end as status
from audit_keys p
full outer join classic c
  on p.level = c.level and p.hs = c.hs and p.flow = c.flow and p.year = c.year
 and p.reporterCode = c.reporterCode and p.partnerCode = c.partnerCode and p.cmdCode = c.cmdCode;

-- Per audit slot: how many keys match, differ, or exist on one side only.
select level, hs, flow, year,
       count(*) as keys,
       count(*) filter (where status = 'match') as match,
       count(*) filter (where status in ('value_differs', 'weight_differs', 'value_and_weight_differ')) as differ,
       count(*) filter (where status = 'plus_only') as plus_only,
       count(*) filter (where status = 'classic_only') as classic_only,
       count(*) filter (where status = 'plus_has_no_total') as plus_no_total,
       count(*) filter (where status = 'plus_only_no_total') as plus_only_no_total
from audit_compare
group by level, hs, flow, year
order by level, hs, flow, year;

-- Every key that is not a match (first 50, worst value gaps first).
select level, hs, flow, year, reporterCode, partnerCode, cmdCode, status,
       plus_value, classic_value, plus_wgt, classic_wgt,
       round(100 * value_gap, 4) as value_gap_pct, round(100 * wgt_gap, 4) as wgt_gap_pct
from audit_compare
where status <> 'match'
order by value_gap desc, wgt_gap desc, level, hs, flow, year, reporterCode, partnerCode, cmdCode
limit 50;
