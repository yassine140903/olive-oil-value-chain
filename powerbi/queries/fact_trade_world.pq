// fact_trade_world (D15): grain reporter x commodity line x flow x year, 2012-2025, partner = World.
// Source: data/marts/fact_trade_world.parquet (dbt, M2). Loaded as a fact table.
// Query name in Power BI: fact_trade_world
let
    // Where the file is. DataFolder may end with a slash or not.
    FilePath = Text.TrimEnd(DataFolder, {"\", "/"}) & "\fact_trade_world.parquet",
    ParquetSource = Parquet.Document(File.Contents(FilePath)),

    // Explicit types for every column (never rely on the automatic type detection for a model).
    SetColumnTypes = Table.TransformColumnTypes(
        ParquetSource,
        {
            {"reporter_code", Int64.Type},
            {"commodity_code", type text},
            {"flow_code", type text},
            {"year", Int64.Type},
            {"value_usd", type number},
            {"net_weight_kg", type number},
            {"weight_status", type text},
            {"is_hs4_remainder", type logical}
        }
    ),

    // Null handling (D9): a weight of 0 is "no weight", never a real zero. It becomes null so SUM stays blank and
    // the unit value is blank rather than 0 or infinite. dbt already delivers null, this is the safety net.
    ZeroWeightToNull = Table.ReplaceValue(SetColumnTypes, 0, null, Replacer.ReplaceValue, {"net_weight_kg"}),

    // Same rule from the other side: a line whose weight_status is "missing" carries no weight, whatever the column says.
    MissingStatusWeightToNull = Table.ReplaceValue(
        ZeroWeightToNull,
        each [net_weight_kg],
        each if [weight_status] = "missing" then null else [net_weight_kg],
        Replacer.ReplaceValue,
        {"net_weight_kg"}
    ),
    // Table.ReplaceValue with a function drops the column type to "any" (Power BI would load it as text): set it back to number.
    RetypeWeightAsNumber = Table.TransformColumnTypes(MissingStatusWeightToNull, {{"net_weight_kg", type number}}),

    // No silent failure: value_usd must be present on every row (dbt tests it). If not, the refresh stops here
    // with a message instead of loading a hole that would turn into a wrong total.
    AssertEveryRowHasValue = if List.NonNullCount(Table.Column(RetypeWeightAsNumber, "value_usd")) = Table.RowCount(RetypeWeightAsNumber)
        then RetypeWeightAsNumber
        else error "fact_trade_world: value_usd is null on at least one row",

    // Duplicate check on the grain. dbt guarantees it is unique; a duplicate would double a total, so stop instead of dropping silently.
    AssertGrainIsUnique = if Table.RowCount(Table.Distinct(AssertEveryRowHasValue, {"reporter_code", "commodity_code", "flow_code", "year"})) = Table.RowCount(AssertEveryRowHasValue)
        then AssertEveryRowHasValue
        else error "fact_trade_world: duplicate rows on (reporter_code, commodity_code, flow_code, year)"
in
    AssertGrainIsUnique
