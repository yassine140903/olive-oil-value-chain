-- Audit check 3 (D6): do the breakdown rows add up to the clean total? Per key and per dimension:
--   customs   : sum over customsCode <> C00 (motCode 0, partner2Code 0)   vs the C00/0/0 value
--   transport : sum over motCode <> 0      (customsCode C00, partner2Code 0)
--   partner2  : sum over partner2Code <> 0 (customsCode C00, motCode 0)
-- A key is "checked" for a dimension when it has a clean total and at least one row in that dimension.
-- "Within 0.5%" means gap <= 0.005, with gap = |sum - total| / the larger of the two. The partition is NOT assumed:
-- we only report.
create or replace view audit_partition as
select level, hs, flow, year, reporterCode, partnerCode, cmdCode, dimension, total_value, dim_rows, dim_sum,
       rel_gap(dim_sum, total_value) as gap
from (
    select level, hs, flow, year, reporterCode, partnerCode, cmdCode, total_value,
           unnest(['customs', 'transport', 'partner2']) as dimension,
           unnest([customs_rows, mot_rows, partner2_rows]) as dim_rows,
           unnest([customs_value, mot_value, partner2_value]) as dim_sum
    from audit_keys
    where total_rows > 0
)
where dim_rows > 0;

-- Per audit slot and dimension: keys checked, keys within 0.5%, keys outside, worst gap.
select level, hs, flow, year, dimension,
       count(*) as keys_checked,
       count(*) filter (where gap <= 0.005) as within_0_5_pct,
       count(*) filter (where gap > 0.005) as outside,
       round(100 * max(gap), 3) as worst_gap_pct
from audit_partition
group by level, hs, flow, year, dimension
order by level, hs, flow, year, dimension;

-- Worst mismatches overall (first 30).
select level, hs, flow, year, reporterCode, partnerCode, cmdCode, dimension,
       total_value, dim_sum, dim_rows, round(100 * gap, 3) as gap_pct
from audit_partition
where gap > 0.005
order by gap desc, total_value desc
limit 30;
