// dim_commodity (D16): HS6 lines of both HS vintages plus the two "not split by grade" remainder members.
// Source: data/marts/dim_commodity.parquet (10 rows). The page filter on heading = "1509" uses this table (D20).
// Query name in Power BI: dim_commodity
let
    FilePath = Text.TrimEnd(DataFolder, {"\", "/"}) & "\dim_commodity.parquet",
    ParquetSource = Parquet.Document(File.Contents(FilePath)),

    SetColumnTypes = Table.TransformColumnTypes(
        ParquetSource,
        {
            {"commodity_code", type text},
            {"heading", type text},
            {"grade_group", type text},
            {"grade", type text},
            {"hs6_description", type text},
            {"classification_vintages", type text},
            {"is_hs4_remainder", type logical}
        }
    ),

    // Null handling: the two remainder members never appear in a Comtrade file, so their vintage list is null.
    // Say so instead of leaving a blank in the slicer or tooltip.
    NullVintagesToLabel = Table.ReplaceValue(SetColumnTypes, null, "n/a (derived line)", Replacer.ReplaceValue, {"classification_vintages"}),

    // Custom column for readable labels in tooltips and tables: "150920 extra virgin", "1509R not split by grade".
    AddCommodityLabel = Table.AddColumn(NullVintagesToLabel, "commodity_label", each [commodity_code] & " " & [grade], type text),

    // Custom column used as "Sort by column" for grade_group (alphabetical order would put "not split" before "other").
    AddGradeGroupSort = Table.AddColumn(
        AddCommodityLabel,
        "grade_group_sort",
        each if [grade_group] = "virgin" then 1
             else if [grade_group] = "other / refined" then 2
             else if [grade_group] = "pomace" then 3
             else 4,
        Int64.Type
    ),

    SortByCode = Table.Sort(AddGradeGroupSort, {{"commodity_code", Order.Ascending}})
in
    SortByCode
