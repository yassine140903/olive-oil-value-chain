-- One row per known country code: every code in the reference list (data/raw/reference/Reporters.json, name and iso3
-- as-is) plus the codes it lacks (World, areas nes, bunkers, ...) from the country_extras seed. Built from the known
-- codes, not from the codes used in the facts, so the relationships tests on the facts catch a fact code that neither
-- source knows. Codes are unique: if a code were in both sources or twice in the reference, the reference wins, then the
-- smallest name, then the smallest iso3 (deterministic).
-- Display names, regions, is_eu, is_bulk_origin are Power Query's job (D17), not added here.
{{ config(materialized='external', location=var('marts_root') ~ '/dim_country.parquet', format='parquet') }}
with known as (
    select code, iso3, name, 'reporters_reference' as name_source, 1 as source_rank
    from {{ ref('stg_reference_reporters') }}
    union all
    select code, iso3, name, 'country_extras_seed', 2 from {{ ref('country_extras') }}
)
select code, iso3, name, name_source
from known
qualify row_number() over (partition by code order by source_rank, name, iso3 nulls last) = 1
order by code
