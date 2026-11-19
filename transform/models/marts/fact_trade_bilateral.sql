-- D15: grain (reporter_code, partner_code, commodity_code, flow_code, year), years from the bilateral_year_* vars (2023). partner_code 0 (World) rows are
-- kept on purpose: dropping them is Power Query's job (D17).
{{ config(materialized='external', location=var('marts_root') ~ '/fact_trade_bilateral.parquet', format='parquet') }}
select * from (
    {{ trade_lines_with_remainder('stg_comtrade_bilateral', 'int_trade_bilateral_hs4_recon', ['reporter_code', 'partner_code']) }}
)
where year between {{ var('bilateral_year_start') }} and {{ var('bilateral_year_end') }}
order by reporter_code, partner_code, flow_code, commodity_code
