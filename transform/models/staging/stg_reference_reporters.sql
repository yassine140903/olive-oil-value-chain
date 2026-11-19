-- Country reference list (data/raw/reference/Reporters.json, pulled once). Names as the reference gives them.
select r.reporterCode as code, r.reporterCodeIsoAlpha3 as iso3, r.reporterDesc as name
from (
    select unnest(results) as r
    from read_json(
        '{{ raw_root() }}/reference/Reporters.json',
        columns = {results: 'STRUCT(reporterCode BIGINT, reporterCodeIsoAlpha3 VARCHAR, reporterDesc VARCHAR)[]'}
    )
)
