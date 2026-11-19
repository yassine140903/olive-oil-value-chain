-- D16: per reporter_code / partner_code + flow + year + heading, the fact value sum equals the HS4 value within 1 USD.
-- Excluded: the cases the warn tests report (HS6 sum above HS4 by more than 1 USD), where no remainder line is emitted
-- by design. Cases with HS6 but no HS4 have no HS4 value to compare to and are reported by a warn test as well.
with fact as (
    select f.reporter_code, f.partner_code, f.flow_code, f.year, c.heading, sum(f.value_usd) as fact_value
    from {{ ref('fact_trade_bilateral') }} f
    join {{ ref('dim_commodity') }} c using (commodity_code)
    group by all
)
select r.*, fact.fact_value
from {{ ref('int_trade_bilateral_hs4_recon') }} r
left join fact using (reporter_code, partner_code, flow_code, year, heading)
where r.has_hs4
  and not (r.has_hs6 and r.hs6_value - r.hs4_value > 1)
  and r.year between {{ var('bilateral_year_start') }} and {{ var('bilateral_year_end') }}
  and abs(coalesce(fact.fact_value, 0) - r.hs4_value) > 1
