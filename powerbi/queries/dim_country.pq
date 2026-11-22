// dim_country (D17, D21, D24): one row per known Comtrade country / area code (269), plus display_label, is_eu, region, trade_role and is_bulk_origin.
// Source: data/marts/dim_country.parquet (dbt). The reference name comes from the Comtrade reporter list.
// Query name in Power BI: dim_country. dim_partner is a reference of this query (see dim_partner.pq).
let
    FilePath = Text.TrimEnd(DataFolder, {"\", "/"}) & "\dim_country.parquet",
    ParquetSource = Parquet.Document(File.Contents(FilePath)),

    SetColumnTypes = Table.TransformColumnTypes(
        ParquetSource,
        {{"code", Int64.Type}, {"iso3", type text}, {"name", type text}, {"name_source", type text}}
    ),

    // Cleaning: stray spaces out of the text columns; an empty iso3 is "no ISO code" (World, areas nes, bunkers), so it becomes null.
    TrimText = Table.TransformColumns(SetColumnTypes, {{"name", Text.Trim, type text}, {"iso3", Text.Trim, type text}}),
    EmptyIso3ToNull = Table.ReplaceValue(TrimText, "", null, Replacer.ReplaceValue, {"iso3"}),

    // Display labels. Rule: the reference name unless this table has a shorter / clearer label.
    //   490 is Comtrade's "Other Asia, nes", the code under which Taiwan's trade is published, so it is labelled Taiwan (D17).
    //   The rest shortens long Comtrade names among the largest olive-oil traders (and a few other long ones).
    // Keep this list identical to label_override in powerbi/reference/expected.sql.
    LabelOverrides = Table.FromRows(
        {
            {490, "Taiwan"},
            {842, "United States"},
            {410, "South Korea"},
            {643, "Russia"},
            {784, "UAE"},
            {344, "Hong Kong"},
            {275, "Palestine"},
            {214, "Dominican Republic"},
            {446, "Macao"},
            {498, "Moldova"},
            {834, "Tanzania"},
            {408, "North Korea"},
            {418, "Laos"},
            {180, "DR Congo"},
            {68, "Bolivia"}
        },
        type table [override_code = Int64.Type, override_label = text]
    ),
    MergeLabelOverrides = Table.NestedJoin(EmptyIso3ToNull, {"code"}, LabelOverrides, {"override_code"}, "override_match", JoinKind.LeftOuter),
    ExpandOverrideLabel = Table.ExpandTableColumn(MergeLabelOverrides, "override_match", {"override_label"}, {"override_label"}),

    // Fallback to the reference name when there is no override. Null handling is explicit here.
    AddDisplayLabel = Table.AddColumn(ExpandOverrideLabel, "display_label", each if [override_label] <> null then [override_label] else [name], type text),
    RemoveOverrideHelperColumn = Table.RemoveColumns(AddDisplayLabel, {"override_label"}),

    // The map needs an ISO code for Taiwan: the reference gives the placeholder "S19" for code 490.
    FixTaiwanIso3 = Table.ReplaceValue(
        RemoveOverrideHelperColumn,
        each [iso3],
        each if [code] = 490 then "TWN" else [iso3],
        Replacer.ReplaceValue,
        {"iso3"}
    ),

    // EU27 by Comtrade code (current members, no UK). Codes checked against dim_country.parquet; note France is 251 (not 250),
    // Belgium 56, Italy 380 (not 381). Static list: it flags today's EU, not membership by year.
    Eu27Codes = {40, 56, 100, 191, 196, 203, 208, 233, 246, 251, 276, 300, 348, 372, 380, 428, 440, 442, 470, 528, 616, 620, 642, 703, 705, 724, 752},
    AddIsEu = Table.AddColumn(FixTaiwanIso3, "is_eu", each List.Contains(Eu27Codes, [code]), type logical),

    // Regions for page 2 (D24): a hand-made list that follows the olive-oil story (Mediterranean producers vs markets) rather
    // than UN M49. Precedence: this map first; then an EU member not in the map is "Other EU"; everything else "Rest of world".
    // Keep this map identical to region_map in powerbi/reference/expected.sql.
    RegionMap = Table.FromRows(
        {
            {724, "EU Mediterranean"}, {380, "EU Mediterranean"}, {300, "EU Mediterranean"}, {620, "EU Mediterranean"},
            {251, "EU Mediterranean"}, {191, "EU Mediterranean"}, {196, "EU Mediterranean"}, {470, "EU Mediterranean"},
            {705, "EU Mediterranean"},
            {788, "North Africa"}, {504, "North Africa"}, {12, "North Africa"}, {818, "North Africa"}, {434, "North Africa"},
            {792, "Middle East"}, {760, "Middle East"}, {422, "Middle East"}, {400, "Middle East"}, {376, "Middle East"},
            {275, "Middle East"}, {682, "Middle East"}, {784, "Middle East"}, {368, "Middle East"}, {364, "Middle East"},
            {414, "Middle East"}, {634, "Middle East"}, {512, "Middle East"}, {48, "Middle East"}, {887, "Middle East"},
            {842, "North America"}, {124, "North America"}, {484, "North America"},
            {76, "Latin America"}, {32, "Latin America"}, {152, "Latin America"}, {170, "Latin America"}, {604, "Latin America"},
            {858, "Latin America"}, {218, "Latin America"}, {862, "Latin America"}, {600, "Latin America"}, {68, "Latin America"},
            {188, "Latin America"}, {591, "Latin America"}, {320, "Latin America"}, {214, "Latin America"}, {192, "Latin America"},
            {222, "Latin America"}, {340, "Latin America"}, {558, "Latin America"},
            {156, "Asia-Pacific"}, {392, "Asia-Pacific"}, {410, "Asia-Pacific"}, {699, "Asia-Pacific"}, {36, "Asia-Pacific"},
            {554, "Asia-Pacific"}, {490, "Asia-Pacific"}, {344, "Asia-Pacific"}, {702, "Asia-Pacific"}, {458, "Asia-Pacific"},
            {764, "Asia-Pacific"}, {360, "Asia-Pacific"}, {608, "Asia-Pacific"}, {704, "Asia-Pacific"},
            {826, "Other Europe"}, {757, "Other Europe"}, {579, "Other Europe"}, {643, "Other Europe"}, {804, "Other Europe"},
            {8, "Other Europe"}, {688, "Other Europe"}, {499, "Other Europe"}, {70, "Other Europe"}, {807, "Other Europe"},
            {352, "Other Europe"}
        },
        type table [region_code = Int64.Type, region_name = text]
    ),
    MergeRegion = Table.NestedJoin(AddIsEu, {"code"}, RegionMap, {"region_code"}, "region_match", JoinKind.LeftOuter),
    ExpandRegionName = Table.ExpandTableColumn(MergeRegion, "region_match", {"region_name"}, {"region_name"}),
    AddRegion = Table.AddColumn(
        ExpandRegionName,
        "region",
        each if [region_name] <> null then [region_name] else if [is_eu] then "Other EU" else "Rest of world",
        type text
    ),
    RemoveRegionHelperColumn = Table.RemoveColumns(AddRegion, {"region_name"}),

    // Guard: every code of the region map must exist in the reference (a typo would silently fall to "Rest of world").
    AssertRegionCodesExist = if List.ContainsAll(RemoveRegionHelperColumn[code], RegionMap[region_code])
        then RemoveRegionHelperColumn
        else error "dim_country: a region code is missing from the reference list",

    // Trade role for the D8 comparison: the bulk origins vs the bottling hub vs Spain, which is both a producer and a hub (D24).
    // Static, by code; everything else is "Other".
    AddTradeRole = Table.AddColumn(
        AssertRegionCodesExist,
        "trade_role",
        each if List.Contains({788, 792, 504}, [code]) then "Bulk origin"
            else if [code] = 380 then "Bottling hub"
            else if [code] = 724 then "Producer and hub"
            else "Other",
        type text
    ),
    AddIsBulkOrigin = Table.AddColumn(AddTradeRole, "is_bulk_origin", each [trade_role] = "Bulk origin", type logical),

    // Guard: all 27 codes must exist in the reference. If a code is wrong or missing the refresh stops with a message.
    AssertEu27Complete = if Table.RowCount(Table.SelectRows(AddIsBulkOrigin, each [is_eu])) = List.Count(Eu27Codes)
        then AddIsBulkOrigin
        else error "dim_country: not all 27 EU codes were found in the reference list",

    // Code is the key the facts join on: check it is unique before loading.
    AssertCodeIsUnique = if Table.RowCount(Table.Distinct(AssertEu27Complete, {"code"})) = Table.RowCount(AssertEu27Complete)
        then AssertEu27Complete
        else error "dim_country: duplicate code",

    SortByCode = Table.Sort(AssertCodeIsUnique, {{"code", Order.Ascending}})
in
    SortByCode
