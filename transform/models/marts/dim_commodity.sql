-- One row per commodity code in the facts: HS6 codes of both HS vintages plus the two HS4 remainder members (D16).
-- grade_group is stable across vintages; grade is finer where the vintage allows. The codes and descriptions come from
-- the commodity_map seed; a code in the data that is not in the seed fails the `no_unmapped_commodity_codes` test and
-- the relationships tests on the facts. classification_vintages = the classificationCode values seen in raw
-- (Comtrade labels: H1 = HS1996, H2 = HS2002, H3 = HS2007, H4 = HS2012, H5 = HS2017, H6 = HS2022), null if never seen.
{{ config(materialized='external', location=var('marts_root') ~ '/dim_commodity.parquet', format='parquet') }}
with seen as (
    select cmd_code as commodity_code,
           string_agg(distinct classification_code, ', ' order by classification_code) as classification_vintages
    from (
        select cmd_code, classification_code from {{ ref('stg_comtrade_world') }} where hs_level = 'hs6'
        union
        select cmd_code, classification_code from {{ ref('stg_comtrade_bilateral') }} where hs_level = 'hs6'
    )
    group by 1
)
select
    m.commodity_code, m.heading, m.grade_group, m.grade, m.hs6_description,
    s.classification_vintages,
    m.is_hs4_remainder
from {{ ref('commodity_map') }} m
left join seen s using (commodity_code)
order by m.commodity_code
