-- Every row of every chosen classic bilateral file, as reported (see macros/comtrade_raw.sql).
{{ config(materialized='view') }}
-- depends_on: {{ ref('stg_comtrade_ok_files') }}
{{ comtrade_raw_rows('bilateral') }}
