// dim_partner (D21): role-playing copy of dim_country for the partner side of fact_trade_bilateral.
// Power BI allows one ACTIVE relationship between two tables, and the bilateral fact needs both the reporter (exporter)
// and the partner (destination) names. So the partner gets its own table: a Power Query REFERENCE of dim_country.
// Create it with: right-click dim_country in the Queries pane > Reference, then rename the new query to dim_partner.
// The Advanced Editor then shows only the lines below. It carries the same columns (code, iso3, name, name_source,
// display_label, is_eu). In the model it relates to fact_trade_bilateral[partner_code] only.
// Query name in Power BI: dim_partner
let
    Source = dim_country
in
    Source
