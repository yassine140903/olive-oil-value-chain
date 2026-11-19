-- Country names. Comtrade answers with reporterDesc = null (the free endpoint), so names come from the reference list
-- (data/raw/reference/Reporters.json, pulled once by `pull reference`). The runner only runs this file when that file
-- exists; otherwise it creates an empty reporter_names view, and the output shows codes only.
create or replace view reporter_names as
select r.reporterCode, r.reporterDesc as name
from (
    select unnest(results) as r
    from read_json(
        'data/raw/reference/Reporters.json',
        columns = {results: 'STRUCT(reporterCode BIGINT, reporterDesc VARCHAR)[]'}
    )
);
