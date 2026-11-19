-- Guard (review fix 1): must return ZERO rows, otherwise profile.py prints the rows and stops (exit 1).
-- Grain: one row per level, hs, reporter, year, flow, partner, commodity code, classification. A duplicate means the
-- same slot was landed twice (e.g. an unsplit file and a split chunk from two runs) and every sum would be inflated.
select level, hs, reporterCode, year, flow, partnerCode, cmdCode, classificationCode, count(*) as copies
from weighted_rows
group by all
having count(*) > 1
order by copies desc
limit 50;
