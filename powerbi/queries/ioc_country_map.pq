// ioc_country_map (D26 decision 3): the IOC name (as written in ioc_balance_versions.parquet) -> the existing dim_country code and what kind of row it is.
// Staging query ("Enable load" off). fact_balance reads it with a left join and STOPS if a name has no entry (no silent drop).
//   entity_type "country": a country, code = its dim_country code (the code under which Comtrade publishes it).
//   entity_type "eu"     : the IOC's EU row (extra-EU trade only for imports and exports). It is NOT the sum of listed countries and is
//                          never added to them. Code 97 (European Union) exists in dim_country, so it is used, not invented.
//   entity_type "world"  : the IOC world total. Code 0 (World) exists in dim_country. It is the is_total row of fact_balance.
//   entity_type "group"  : a residual line of the IOC tables, no country behind it, so NO code (null; no code is invented):
//        "Other producing countries" and "Other non-producing countries" are the detail rows of HO-W,
//        "Other countries" is the residual of the PDFs, dropped in fact_balance (HO-W lists those countries in detail).
// Taiwan: Comtrade publishes it as code 490 ("Other Asia, nes"), which dim_country labels Taiwan (D17). Palestine is 275, Russia 643, USA 842.
// Keep this list identical to ioc_map in powerbi/reference/expected.sql.
// Query name in Power BI: ioc_country_map
let
    MapRows = Table.FromRows(
        {
            {"Albania", 8, "country"}, {"Algeria", 12, "country"}, {"Argentina", 32, "country"}, {"Australia", 36, "country"},
            {"Azerbaijan", 31, "country"}, {"Bosnia and Herzegovina", 70, "country"}, {"Brazil", 76, "country"}, {"Canada", 124, "country"},
            {"Chile", 152, "country"}, {"China", 156, "country"}, {"Croatia", 191, "country"}, {"Egypt", 818, "country"},
            {"Georgia", 268, "country"}, {"Iran", 364, "country"}, {"Iraq", 368, "country"}, {"Israel", 376, "country"},
            {"Japan", 392, "country"}, {"Jordan", 400, "country"}, {"Lebanon", 422, "country"}, {"Libya", 434, "country"},
            {"Mexico", 484, "country"}, {"Montenegro", 499, "country"}, {"Morocco", 504, "country"}, {"Norway", 579, "country"},
            {"Palestine", 275, "country"}, {"Russia", 643, "country"}, {"Saudi Arabia", 682, "country"}, {"Switzerland", 757, "country"},
            {"Syria", 760, "country"}, {"Taiwan", 490, "country"}, {"Tunisia", 788, "country"}, {"T" & Character.FromNumber(252) & "rkiye", 792, "country"},
            {"USA", 842, "country"}, {"Uruguay", 858, "country"}, {"Uzbekistan", 860, "country"},
            {"EU", 97, "eu"},
            {"World", 0, "world"},
            {"Other producing countries", null, "group"}, {"Other non-producing countries", null, "group"}, {"Other countries", null, "group"}
        },
        type table [country_ioc = text, country_code = Int64.Type, entity_type = text]
    ),

    // Guard: a name is listed once.
    AssertNamesUnique = if Table.RowCount(Table.Distinct(MapRows, {"country_ioc"})) = Table.RowCount(MapRows)
        then MapRows
        else error "ioc_country_map: a name is listed twice",

    // Guard: every code of the map must exist in dim_country (a typo would break the relationship silently).
    CodesInMap = List.Select(Table.Column(AssertNamesUnique, "country_code"), each _ <> null),
    AssertCodesExist = if List.ContainsAll(Table.Column(dim_country, "code"), CodesInMap)
        then AssertNamesUnique
        else error "ioc_country_map: a code of the map is missing from dim_country"
in
    AssertCodesExist
