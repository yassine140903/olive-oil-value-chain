-- D15: grain (reporter_code, commodity_code, flow_code, year), years from the world_year_* vars (2012-2025). HS6 lines as reported plus the HS4
-- remainder line (D16). No unit value column: it is a DAX measure (D17).
{{ config(materialized='external', location=var('marts_root') ~ '/fact_trade_world.parquet', format='parquet') }}
select * from (
    {{ trade_lines_with_remainder('stg_comtrade_world', 'int_trade_world_hs4_recon', ['reporter_code']) }}
)
where year between {{ var('world_year_start') }} and {{ var('world_year_end') }}
order by year, reporter_code, flow_code, commodity_code
