-- D16: per (reporter, partner, flow, year, heading), HS4 value and weight against the HS6 sum, bilateral level.
{{ hs4_hs6_reconciliation('stg_comtrade_bilateral', ['reporter_code', 'partner_code']) }}
