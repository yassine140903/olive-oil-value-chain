-- Every row of every chosen classic world file, as reported (see macros/comtrade_raw.sql).
{{ config(materialized='view') }}
-- depends_on: {{ ref('stg_comtrade_ok_files') }}
{{ comtrade_raw_rows('world') }}
