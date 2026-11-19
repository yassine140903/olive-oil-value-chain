-- Audit (D6) views. plus = full breakdown (D6; the API value is plus, amended). Reads mode=plus only, latest ok file per
-- request key via ok_files (sql/profile/00_setup.sql). The runner skips the audit when no plus file exists yet.

-- Relative gap of two numbers, relative to the larger one (0 = equal, 1 = completely different; null counts as 0).
create or replace macro rel_gap(a, b) as
    coalesce(abs(coalesce(a, 0) - coalesce(b, 0)) / nullif(greatest(abs(coalesce(a, 0)), abs(coalesce(b, 0))), 0), 0);

create or replace view plus_rows as
select
    regexp_extract(path, 'level=([a-z]+)', 1) as level,
    regexp_extract(path, 'hs=(hs[46])', 1)    as hs,
    r.*
from (
    select
        regexp_extract(replace(filename, '\', '/'), '(run=[^/]+/.*)$', 1) as file_key,
        replace(filename, '\', '/') as path,
        unnest(data) as r
    from read_json(
        'data/raw/comtrade/run=*/mode=plus/level=*/hs=*/flow=*/period=*/chunk=*/response.json.gz',
        columns = {
            data: 'STRUCT(
                period BIGINT, reporterCode BIGINT, reporterDesc VARCHAR, flowCode VARCHAR,
                partnerCode BIGINT, partnerDesc VARCHAR, partner2Code BIGINT, cmdCode VARCHAR, classificationCode VARCHAR,
                customsCode VARCHAR, motCode BIGINT, qtyUnitCode BIGINT, qty DOUBLE, netWgt DOUBLE,
                isNetWgtEstimated BOOLEAN, isQtyEstimated BOOLEAN, primaryValue DOUBLE, isReported BOOLEAN, isAggregate BOOLEAN
            )[]'
        },
        filename = true,
        hive_partitioning = false,
        maximum_object_size = 33554432   -- 32 MB: the largest audit file (bilateral) is about 16 MB (D6)
    )
)
where file_key in (select file_key from ok_files);

-- One row per audit key (D6): audit slot (level, hs, flow, year) + reporter, partner, commodity.
-- clean total = customsCode C00, motCode 0, partner2Code 0. The three breakdown dimensions vary one field at a time.
create or replace view audit_keys as
with tagged as (
    select *,
        coalesce(customsCode = 'C00' and motCode = 0 and partner2Code = 0, false) as is_total,
        coalesce(customsCode <> 'C00' and motCode = 0 and partner2Code = 0, false) as is_customs,
        coalesce(customsCode = 'C00' and motCode <> 0 and partner2Code = 0, false) as is_mot,
        coalesce(customsCode = 'C00' and motCode = 0 and partner2Code <> 0, false) as is_partner2
    from plus_rows
)
select
    level, hs, flowCode as flow, period as year, reporterCode, partnerCode, cmdCode,
    count(*) as rows,
    count(*) filter (where is_total) as total_rows,
    sum(primaryValue) filter (where is_total) as total_value,
    sum(netWgt) filter (where is_total) as total_wgt,
    count(*) filter (where is_customs) as customs_rows,
    sum(primaryValue) filter (where is_customs) as customs_value,
    count(*) filter (where is_mot) as mot_rows,
    sum(primaryValue) filter (where is_mot) as mot_value,
    count(*) filter (where is_partner2) as partner2_rows,
    sum(primaryValue) filter (where is_partner2) as partner2_value
from tagged
group by level, hs, flowCode, period, reporterCode, partnerCode, cmdCode;

-- The classic side (world files from raw_rows in 00_setup.sql, bilateral files from 00_views_bilateral.sql), one row per key.
create or replace view audit_classic_keys as
select level, hs, flowCode as flow, period as year, reporterCode, partnerCode, cmdCode,
       count(*) as rows, sum(primaryValue) as value, sum(netWgt) as wgt
from (
    select level, hs, period, flowCode, reporterCode, partnerCode, cmdCode, primaryValue, netWgt from raw_rows
    union all
    select level, hs, period, flowCode, reporterCode, partnerCode, cmdCode, primaryValue, netWgt from classic_bilateral_rows
)
group by level, hs, flowCode, period, reporterCode, partnerCode, cmdCode;
