-- Completeness: every classic-mode request that any manifest line mentions must have a chosen good file in
-- stg_comtrade_ok_files. Without it a failed or never-retried HS6 slice would silently turn into a full-value
-- "not split by grade" remainder line (D16). Returns one row per missing request key.
--   * Classic = breakdownMode "classic" in the request key (landing.request_key). Audit calls (plus) have their own keys
--     and are out of scope; the canary (purpose 'canary') is a health check without a file by design.
--   * A call that hit the record cap is split by reporter (D2): the parent line has at_cap and no file, the halves have
--     their own keys (with reporterCode). The parent counts as covered when a chosen file has the same request except
--     reporterCode.
-- Requests that no manifest mentions at all cannot be seen here: build.py checks them against the pull plans.
with classic as (
    select request_key, bool_or(at_cap) as ever_at_cap
    from {{ ref('stg_comtrade_manifest') }}
    where purpose = 'plan'
      and json_extract_string(request_key, '$.params.breakdownMode') = 'classic'
    group by request_key
),
chosen as (
    select request_key,
           json_extract_string(request_key, '$.params.reporterCode') is not null as is_split_part,
           concat_ws('|',
               json_extract_string(request_key, '$.params.breakdownMode'),
               json_extract_string(request_key, '$.params.period'),
               json_extract_string(request_key, '$.params.cmdCode'),
               json_extract_string(request_key, '$.params.flowCode'),
               coalesce(json_extract_string(request_key, '$.params.partnerCode'), '-')) as slice
    from {{ ref('stg_comtrade_ok_files') }}
)
select c.request_key
from classic c
where c.request_key not in (select request_key from chosen)
  and not (
      c.ever_at_cap
      and concat_ws('|',
              json_extract_string(c.request_key, '$.params.breakdownMode'),
              json_extract_string(c.request_key, '$.params.period'),
              json_extract_string(c.request_key, '$.params.cmdCode'),
              json_extract_string(c.request_key, '$.params.flowCode'),
              coalesce(json_extract_string(c.request_key, '$.params.partnerCode'), '-'))
          in (select slice from chosen where is_split_part)
  )
