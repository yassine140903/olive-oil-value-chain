-- D9 gate, step 0: read the raw layer (D4) and build the row-level views the other queries use.
-- Run from the project root (src/oliveoil/profile.py does this). Reads only mode=classic (D6) and level=world.

-- One line per call, from every run.
create or replace view manifest as
select * from read_json(
    'data/raw/comtrade/run=*/_manifest.jsonl',
    format = 'newline_delimited',
    hive_partitioning = false,          -- paths contain run=..., mode=...: keep them as plain text
    columns = {
        run: 'VARCHAR', logged_at: 'VARCHAR', purpose: 'VARCHAR', request_key: 'VARCHAR',
        status: 'BIGINT', ok: 'BOOLEAN', rows: 'BIGINT', at_cap: 'BOOLEAN',
        file: 'VARCHAR', error: 'VARCHAR', warnings: 'VARCHAR[]'
    }
);

-- Good files per request key (D4: "latest" is decided per request, not per run).
-- A failed call has no file; an audit call (mode=full) has its own request key (D6), so it never replaces a classic one.
create or replace view ok_candidates as
select run || '/' || file as file_key, request_key, run, logged_at, rows
from manifest
where ok and file is not null;

create or replace view newest_ok as
select * from ok_candidates
qualify row_number() over (partition by request_key order by run desc, logged_at desc) = 1;

create or replace view newest_nonempty_ok as
select * from ok_candidates
where rows > 0
qualify row_number() over (partition by request_key order by run desc, logged_at desc) = 1;

-- Review fix 2 (amends D4/D5.4): the newest good file wins, EXCEPT when it is empty (rows = 0) and an older good file
-- of the same request has rows: then the newest non-empty one is used, so an empty re-pull cannot replace good data.
create or replace view ok_files as
select
    case when n.rows = 0 and ne.file_key is not null then ne.file_key else n.file_key end as file_key,
    n.request_key,
    case when n.rows = 0 and ne.file_key is not null then ne.run else n.run end as run
from newest_ok n
left join newest_nonempty_ok ne using (request_key);

-- Every case where the exception above applied. profile.py prints this as a WARNING.
create or replace view empty_overrides as
select n.request_key, n.run as skipped_empty_run, ne.run as chosen_run
from newest_ok n
join newest_nonempty_ok ne using (request_key)
where n.rows = 0
order by n.request_key;

-- Every row of every good classic world file (review fix 5: the gate reads level=world only, bilateral files are not read). Columns are declared on purpose: qty and altQty are often all null,
-- which breaks type guessing (D4). Only the fields the gate needs are read.
create or replace view raw_rows as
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
        'data/raw/comtrade/run=*/mode=classic/level=world/hs=*/flow=*/period=*/chunk=*/response.json.gz',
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
        maximum_object_size = 33554432   -- 32 MB: the largest expected file is about 16 MB (D4, D6)
    )
)
where file_key in (select file_key from ok_files);

-- D9: weight = netWgt, else qty when the unit is kg (qtyUnitCode 8). Null or 0 means missing.
-- Review fix 3: the estimated flag follows the weight's source: netWgt -> isNetWgtEstimated, qty -> isQtyEstimated.
-- (The field name isQtyEstimated is to be confirmed on the first real response; if absent it reads as null = false.)
create or replace view weighted_rows as
select
    level, hs, period as year, reporterCode, reporterDesc, flowCode as flow, partnerCode, cmdCode, classificationCode,
    primaryValue as value,
    coalesce(nullif(netWgt, 0), case when qtyUnitCode = 8 then nullif(qty, 0) end) as weight_kg,
    case
        when netWgt > 0 then coalesce(isNetWgtEstimated, false)
        when qtyUnitCode = 8 and qty > 0 then coalesce(isQtyEstimated, false)
        else false
    end as weight_is_estimated
from raw_rows;

select level, hs, count(*) as rows, count(distinct reporterCode) as reporters, min(year) as first_year, max(year) as last_year
from weighted_rows group by all order by all;
