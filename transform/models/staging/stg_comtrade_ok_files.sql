-- Which raw file to read per request key. Exact port of ok_candidates / newest_ok / newest_nonempty_ok / ok_files in
-- sql/profile/00_setup.sql (D4 "latest is decided per request, not per run"; D11 fix 2): the newest good file wins,
-- EXCEPT when it is empty (rows = 0) and an older good file of the same request has rows.
-- A failed call has no file; an audit call (mode=plus) has its own request key (D6), so it never replaces a classic one.
with ok_candidates as (
    select run || '/' || file as file_key, request_key, run, logged_at, rows
    from {{ ref('stg_comtrade_manifest') }}
    where ok and file is not null
),
newest_ok as (
    select * from ok_candidates
    qualify row_number() over (partition by request_key order by run desc, logged_at desc) = 1
),
newest_nonempty_ok as (
    select * from ok_candidates
    where rows > 0
    qualify row_number() over (partition by request_key order by run desc, logged_at desc) = 1
)
select
    case when n.rows = 0 and ne.file_key is not null then ne.file_key else n.file_key end as file_key,
    n.request_key,
    case when n.rows = 0 and ne.file_key is not null then ne.run else n.run end as run,
    n.rows = 0 and ne.file_key is not null as empty_override_applied
from newest_ok n
left join newest_nonempty_ok ne using (request_key)
