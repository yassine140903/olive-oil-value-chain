-- Every cmdCode in the staged data (HS4 and HS6, world and bilateral) must be a heading (1509, 1510) or a code in the
-- commodity_map seed. Anything else (a new HS vintage code, a stray code) fails here.
select cmd_code, hs_level, count(*) as n
from (
    select cmd_code, hs_level from {{ ref('stg_comtrade_world') }}
    union all
    select cmd_code, hs_level from {{ ref('stg_comtrade_bilateral') }}
)
where not (
    (hs_level = 'hs4' and cmd_code in ('1509', '1510'))
    or (hs_level = 'hs6' and cmd_code in (select commodity_code from {{ ref('commodity_map') }} where not is_hs4_remainder))
)
group by all
