-- Checks, shared views: the classic bilateral files (level=bilateral, mode=classic). Used by the mirror check and by
-- the audit (which compares the bilateral audit slot against classic). Run AFTER sql/profile/00_setup.sql: it reuses
-- that file's `ok_files` view (latest ok file per request key, D4 + D11 fix 2), it does not copy the logic.
-- Same declared columns as raw_rows in 00_setup.sql, plus partnerDesc. Same 32 MB object limit (D4, D6).
create or replace view classic_bilateral_rows as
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
        'data/raw/comtrade/run=*/mode=classic/level=bilateral/hs=*/flow=*/period=*/chunk=*/response.json.gz',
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
        maximum_object_size = 33554432   -- 32 MB
    )
)
where file_key in (select file_key from ok_files);
