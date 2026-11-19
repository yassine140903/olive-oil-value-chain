-- Mirror check (open item of D9/D12): importers' reports of HS 1509 imports FROM Tunisia (partnerCode 788), flow M,
-- 2023, from the classic bilateral files. Needs sql/profile/00_setup.sql and 00_views_bilateral.sql first.
-- partnerCode = 0 (World) rows are dropped (D5.7); here the partner is 788 anyway, the filter just makes it explicit.
--
-- Weight rule as in weighted_rows (sql/profile/00_setup.sql, D9, D11 fix 3): netWgt, else qty when qtyUnitCode = 8 (kg).
-- Null or 0 = missing. The estimated flag follows the weight's source.
-- Class: reported (weight, not estimated) | estimated (weight, flagged estimated) | missing (no weight).
create or replace view mirror_rows as
with weighted as (
    select
        hs, reporterCode, coalesce(reporterDesc, n.name) as reporterDesc, cmdCode, primaryValue as value,
        coalesce(nullif(netWgt, 0), case when qtyUnitCode = 8 then nullif(qty, 0) end) as weight_kg,
        case
            when netWgt > 0 then coalesce(isNetWgtEstimated, false)
            when qtyUnitCode = 8 and qty > 0 then coalesce(isQtyEstimated, false)
            else false
        end as weight_is_estimated
    from classic_bilateral_rows b
    left join reporter_names n using (reporterCode)
    where flowCode = 'M' and period = 2023 and partnerCode = 788 and partnerCode <> 0 and cmdCode like '1509%'
)
select *,
    case when weight_kg is null then 'missing' when weight_is_estimated then 'estimated' else 'reported' end as class
from weighted;
