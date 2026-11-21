// dim_country (D17, D21): one row per known Comtrade country / area code (269), plus display_label and is_eu.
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

    // Guard: all 27 codes must exist in the reference. If a code is wrong or missing the refresh stops with a message.
    AssertEu27Complete = if Table.RowCount(Table.SelectRows(AddIsEu, each [is_eu])) = List.Count(Eu27Codes)
        then AddIsEu
        else error "dim_country: not all 27 EU codes were found in the reference list",

    // Code is the key the facts join on: check it is unique before loading.
    AssertCodeIsUnique = if Table.RowCount(Table.Distinct(AssertEu27Complete, {"code"})) = Table.RowCount(AssertEu27Complete)
        then AssertEu27Complete
        else error "dim_country: duplicate code",

    SortByCode = Table.Sort(AssertCodeIsUnique, {{"code", Order.Ascending}})
in
    SortByCode
