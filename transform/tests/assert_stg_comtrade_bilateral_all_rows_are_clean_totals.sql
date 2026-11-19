-- D6/D13: classic is exactly the clean total. Rows dropped by the defensive C00 / motCode 0 / partner2Code 0 filter
-- must be zero: returns one row (the counts) if any were dropped.
select raw_rows, clean_rows
from (
    select (select count(*) from {{ ref('stg_comtrade_bilateral_raw') }}) as raw_rows,
           (select count(*) from {{ ref('stg_comtrade_bilateral') }}) as clean_rows
)
where raw_rows <> clean_rows
