// stg_bilateral_all_rows: the bilateral mart, typed and cleaned, with NO row filtering.
// Staging query: right-click it in the Queries pane and untick "Enable load" (it feeds two other queries).
// Why it exists: check_bilateral_totals (D21) must see the data before the World and self-trade rows are dropped,
// and fact_trade_bilateral must do the drops as named steps. Both read from here.
// Query name in Power BI: stg_bilateral_all_rows
let
    FilePath = Text.TrimEnd(DataFolder, {"\", "/"}) & "\fact_trade_bilateral.parquet",
    ParquetSource = Parquet.Document(File.Contents(FilePath)),

    SetColumnTypes = Table.TransformColumnTypes(
        ParquetSource,
        {
            {"reporter_code", Int64.Type},
            {"partner_code", Int64.Type},
            {"commodity_code", type text},
            {"flow_code", type text},
            {"year", Int64.Type},
            {"value_usd", type number},
            {"net_weight_kg", type number},
            {"weight_status", type text},
            {"is_hs4_remainder", type logical}
        }
    ),

    // Null handling (D9): zero weight means no weight, it becomes null (never 0).
    ZeroWeightToNull = Table.ReplaceValue(SetColumnTypes, 0, null, Replacer.ReplaceValue, {"net_weight_kg"}),
    MissingStatusWeightToNull = Table.ReplaceValue(
        ZeroWeightToNull,
        each [net_weight_kg],
        each if [weight_status] = "missing" then null else [net_weight_kg],
        Replacer.ReplaceValue,
        {"net_weight_kg"}
    ),
    // Table.ReplaceValue with a function drops the column type to "any" (Power BI would load it as text): set it back to number.
    RetypeWeightAsNumber = Table.TransformColumnTypes(MissingStatusWeightToNull, {{"net_weight_kg", type number}}),

    AssertEveryRowHasValue = if List.NonNullCount(Table.Column(RetypeWeightAsNumber, "value_usd")) = Table.RowCount(RetypeWeightAsNumber)
        then RetypeWeightAsNumber
        else error "stg_bilateral_all_rows: value_usd is null on at least one row",

    AssertGrainIsUnique = if Table.RowCount(Table.Distinct(AssertEveryRowHasValue, {"reporter_code", "partner_code", "commodity_code", "flow_code", "year"})) = Table.RowCount(AssertEveryRowHasValue)
        then AssertEveryRowHasValue
        else error "stg_bilateral_all_rows: duplicate rows on (reporter_code, partner_code, commodity_code, flow_code, year)"
in
    AssertGrainIsUnique
