-- D7: import and export only (no re-exports).
{{ config(materialized='external', location=var('marts_root') ~ '/dim_flow.parquet', format='parquet') }}
select * from (values ('X', 'Export'), ('M', 'Import')) as t(flow_code, flow_name)
