{#
  Raw-layer readers. Paths are relative to the working directory (the repo root, see transform/README.md),
  overridable with --vars '{raw_root: <path>}'.
#}

{% macro raw_root() %}{{ var('raw_root') }}{% endmacro %}

{#
  The chosen classic files of one level ('world' or 'bilateral'), as paths for read_json. stg_comtrade_ok_files holds
  the newest good file per request key (all modes, all levels); file_key there is 'run=<id>/mode=.../response.json.gz',
  relative to <raw_root>/comtrade/. Only runs at execution time (the table must exist): the model that calls this
  macro carries `-- depends_on: {{ ref('stg_comtrade_ok_files') }}` so the DAG orders it after that table.
#}
{% macro comtrade_chosen_files(level) %}
{% set files = [] %}
{% if execute %}
    {% set rows = run_query(
        "select file_key from " ~ ref('stg_comtrade_ok_files')
        ~ " where file_key like '%/mode=classic/level=" ~ level ~ "/%' order by file_key") %}
    {% for row in rows.rows %}
        {% do files.append(raw_root() ~ '/comtrade/' ~ row[0]) %}
    {% endfor %}
    {% if files | length == 0 %}
        {{ exceptions.raise_compiler_error("no good classic " ~ level ~ " file in stg_comtrade_ok_files: nothing to read") }}
    {% endif %}
{% endif %}
{{ return(files) }}
{% endmacro %}

{#
  Every row of every good classic file of one level ('world' or 'bilateral'). Same declared columns as raw_rows in
  sql/profile/00_setup.sql and classic_bilateral_rows in sql/checks/00_views_bilateral.sql (qty and altQty are often
  all null, which breaks type guessing: D4). Only the files chosen by stg_comtrade_ok_files are read (explicit list,
  see comtrade_chosen_files), not every file of every run.
  32 MB object limit: the largest expected classic file is about 16 MB (D4, D6).
#}
{% macro comtrade_raw_rows(level) %}
{% set files = comtrade_chosen_files(level) %}
select
    regexp_extract(path, 'level=([a-z]+)', 1) as level,
    regexp_extract(path, 'hs=(hs[46])', 1)    as hs,
    file_key,
    r.*
from (
    select
        regexp_extract(replace(filename, '\', '/'), '(run=[^/]+/.*)$', 1) as file_key,
        replace(filename, '\', '/') as path,
        unnest(data) as r
    from read_json(
        {% if execute %}[{% for f in files %}'{{ f | replace("'", "''") }}'{{ ", " if not loop.last }}{% endfor %}]{% else %}'{{ raw_root() }}/comtrade/run=*/mode=classic/level={{ level }}/hs=*/flow=*/period=*/chunk=*/response.json.gz'{% endif %},
        columns = {
            data: 'STRUCT(
                period BIGINT, reporterCode BIGINT, reporterDesc VARCHAR, flowCode VARCHAR,
                partnerCode BIGINT, partner2Code BIGINT, cmdCode VARCHAR, classificationCode VARCHAR,
                customsCode VARCHAR, motCode BIGINT, qtyUnitCode BIGINT, qty DOUBLE, netWgt DOUBLE,
                isNetWgtEstimated BOOLEAN, isQtyEstimated BOOLEAN, primaryValue DOUBLE, isReported BOOLEAN, isAggregate BOOLEAN
            )[]'
        },
        filename = true,
        hive_partitioning = false,
        maximum_object_size = 33554432
    )
)
{% endmacro %}

{#
  Clean total rows with the D9 weight logic (port of weighted_rows in sql/profile/00_setup.sql):
  weight = netWgt, else qty when the unit is kg (qtyUnitCode 8); null or 0 = missing; the estimated flag follows the
  weight's source (netWgt -> isNetWgtEstimated, qty -> isQtyEstimated).
  Filter on C00 / motCode 0 / partner2Code 0 is defensive: classic is exactly that (D6/D13).
#}
{% macro comtrade_clean_rows(raw_model) %}
with w as (
    select
        reporterCode   as reporter_code,
        partnerCode    as partner_code,
        flowCode       as flow_code,
        period         as year,
        hs             as hs_level,
        cmdCode        as cmd_code,
        classificationCode as classification_code,
        primaryValue   as value_usd,
        coalesce(nullif(netWgt, 0), case when qtyUnitCode = 8 then nullif(qty, 0) end) as weight_kg,
        case
            when netWgt > 0 then coalesce(isNetWgtEstimated, false)
            when qtyUnitCode = 8 and qty > 0 then coalesce(isQtyEstimated, false)
            else false
        end as weight_is_estimated,
        file_key
    from {{ ref(raw_model) }}
    where customsCode = 'C00' and motCode = 0 and partner2Code = 0
)
select
    reporter_code, partner_code, flow_code, year, hs_level,
    left(cmd_code, 4) as heading,
    cmd_code, classification_code,
    value_usd, weight_kg,
    case
        when weight_kg is null then 'missing'
        when weight_is_estimated then 'estimated'
        else 'reported'
    end as weight_status,
    file_key
from w
{% endmacro %}

{#
  D16 reconciliation: per (reporter, [partner,] flow, year, heading), HS4 value against the HS6 sum.
  `entity_keys` are the key columns before flow_code and year (reporter_code, plus partner_code at bilateral level).
#}
{% macro hs4_hs6_reconciliation(stg_model, entity_keys) %}
{% set k = (entity_keys + ['flow_code', 'year', 'heading']) | join(', ') %}
with hs4 as (
    -- one HS4 row per key (unique_combination test on the staging model): any_value is that row's status
    select {{ k }},
           sum(value_usd) as hs4_value, sum(weight_kg) as hs4_weight, any_value(weight_status) as hs4_weight_status
    from {{ ref(stg_model) }} where hs_level = 'hs4' group by all
),
hs6 as (
    select {{ k }},
           sum(value_usd) as hs6_value, sum(weight_kg) as hs6_weight, count(*) as hs6_lines
    from {{ ref(stg_model) }} where hs_level = 'hs6' group by all
)
select
    {{ k }},
    hs4.hs4_value is not null as has_hs4,
    coalesce(hs6.hs6_lines, 0) > 0 as has_hs6,
    hs4.hs4_value, hs6.hs6_value, hs4.hs4_weight, hs4.hs4_weight_status, hs6.hs6_weight,
    -- signed difference; the facts only take it as a line when it is above 1 USD
    coalesce(hs4.hs4_value, 0) - coalesce(hs6.hs6_value, 0) as remainder_value
from hs4
full outer join hs6 using ({{ k }})
{% endmacro %}

{#
  Fact rows: every HS6 line as reported, plus one remainder line (HS4 minus HS6 sum, D16) per reconciliation key where
  HS4 exists and the remainder is above 1 USD. Remainder code = heading || 'R'.
  Weight of the remainder line: when the key has HS6 lines the remainder is only part of the heading, so the heading
  weight does not describe it: weight null, status 'missing'. When the key has no HS6 line at all the remainder is
  the whole heading total, so it takes the HS4 weight and the HS4 weight status (D9).
#}
{% macro trade_lines_with_remainder(stg_model, recon_model, entity_keys) %}
{% set k = entity_keys | join(', ') %}
select {{ k }}, cmd_code as commodity_code, flow_code, year,
       value_usd, weight_kg as net_weight_kg, weight_status, false as is_hs4_remainder
from {{ ref(stg_model) }}
where hs_level = 'hs6'
union all
select {{ k }}, heading || 'R' as commodity_code, flow_code, year,
       remainder_value as value_usd,
       case when not has_hs6 then hs4_weight end as net_weight_kg,
       case when not has_hs6 then hs4_weight_status else 'missing' end as weight_status,
       true as is_hs4_remainder
from {{ ref(recon_model) }}
where has_hs4 and remainder_value > 1
{% endmacro %}
