-- Audit check 4 (D6): do 2015 and 2023 behave the same? Per audit slot (the two years sit next to each other):
-- reporters in total, reporters with breakdown rows (any row other than the clean total), rows per key.
-- cross_rows = breakdown rows that vary two fields at once; they belong to none of the three partitions of check 3.
select level, hs, flow, year,
       count(distinct reporterCode) as reporters,
       count(distinct reporterCode) filter (where rows > total_rows) as reporters_with_breakdown,
       count(*) as keys,
       count(*) filter (where rows > total_rows) as keys_with_breakdown,
       sum(rows) as rows,
       round(sum(rows) / count(*), 2) as rows_per_key,
       max(rows) as max_rows_per_key,
       sum(rows - total_rows - customs_rows - mot_rows - partner2_rows) as cross_rows
from audit_keys
group by level, hs, flow, year
order by level, hs, flow, year;
