// fact_trade_bilateral (D15, D17, D21): grain reporter x partner x commodity line x flow x year, 2023 only.
// Built from stg_bilateral_all_rows with two named drop steps, in this order (D21):
//   1. drop partner_code = 0 (the "World" rows). They are the sum of the partner rows (see check_bilateral_totals),
//      so keeping them would count every flow twice. This is the "remove duplicates" step of the brief (7.1, 7.6).
//   2. drop reporter_code = partner_code (self-trade, D18: for example Tunisia reporting imports from Tunisia).
// Query name in Power BI: fact_trade_bilateral
let
    Source = stg_bilateral_all_rows,

    // Step 1: partner = World (code 0) holds the totals, not a partner.
    DropWorldPartnerRows = Table.SelectRows(Source, each [partner_code] <> 0),

    // Step 2: a country is not its own trading partner. Done after step 1 so check_bilateral_totals (which runs before both) stays exact.
    DropSelfTradeRows = Table.SelectRows(DropWorldPartnerRows, each [reporter_code] <> [partner_code])
in
    DropSelfTradeRows
