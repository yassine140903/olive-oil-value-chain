-- D16: a remainder line is above the 1 USD emission threshold. Its weight follows the recon key: null and 'missing' when
-- the key has HS6 lines (the remainder is only part of the heading), the HS4 weight and its status when the key has no
-- HS6 line (the remainder is the whole heading). A weight is present only together with a 'reported' / 'estimated' status.
select f.*, r.has_hs6
from {{ ref('fact_trade_bilateral') }} f
left join {{ ref('int_trade_bilateral_hs4_recon') }} r
    on r.reporter_code = f.reporter_code and r.partner_code = f.partner_code and r.flow_code = f.flow_code
   and r.year = f.year and r.heading || 'R' = f.commodity_code
where f.is_hs4_remainder
  and (
      f.value_usd <= 1
      or r.reporter_code is null
      or (r.has_hs6 and (f.net_weight_kg is not null or f.weight_status <> 'missing'))
      or (f.net_weight_kg is not null and f.weight_status = 'missing')
      or (f.net_weight_kg is null and f.weight_status <> 'missing')
  )
