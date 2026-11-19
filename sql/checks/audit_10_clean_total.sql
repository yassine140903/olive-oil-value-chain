-- Audit check 1 (D6): every plus key must have a clean total row (customsCode C00, motCode 0, partner2Code 0).
-- Information only, nothing stops. A key without one would need a top-up pull in plus mode (D6 consequences).

-- Per audit slot: keys, keys with exactly one clean total, without any, with more than one (should be 0).
select level, hs, flow, year,
       count(*) as keys,
       count(*) filter (where total_rows = 1) as with_total,
       count(*) filter (where total_rows = 0) as without_total,
       count(*) filter (where total_rows > 1) as duplicated_total,
       sum(rows) as rows
from audit_keys
group by level, hs, flow, year
order by level, hs, flow, year;

-- The keys without a clean total (first 50).
select level, hs, flow, year, reporterCode, partnerCode, cmdCode, rows
from audit_keys
where total_rows = 0
order by level, hs, flow, year, reporterCode, partnerCode, cmdCode
limit 50;
