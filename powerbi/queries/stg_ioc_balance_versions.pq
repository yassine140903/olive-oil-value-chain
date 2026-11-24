// stg_ioc_balance_versions (D26): every published version of the IOC balances, typed and checked, with NO row filtering.
// Source: data/marts/ioc_balance_versions.parquet, written by `uv run python -m oliveoil.ioc` (HO-W.xls plus the PDFs 116, 118, 120, 122).
// Staging query: right-click it in the Queries pane and untick "Enable load" (it feeds fact_balance only).
// One row per source file x crop year x name as printed x indicator (P production, I imports, E exports, C consumption), value in kt
// (1 kt = 1,000 tonnes). A blank cell of the source gives no row (blank is not zero). Statuses: Final, Provisional, Estimated.
// Choosing the newest version, dropping the PDF residual and mapping the names is fact_balance's job, so the steps stay visible there.
// Query name in Power BI: stg_ioc_balance_versions
let
    FilePath = Text.TrimEnd(DataFolder, {"\", "/"}) & "\ioc_balance_versions.parquet",
    ParquetSource = Parquet.Document(File.Contents(FilePath)),

    // Explicit types for every column (never rely on the automatic type detection for a model).
    SetColumnTypes = Table.TransformColumnTypes(
        ParquetSource,
        {
            {"source_file", type text},
            {"published_date", type date},
            {"source_priority", Int64.Type},
            {"status", type text},
            {"crop_year", type text},
            {"country_ioc", type text},
            {"indicator", type text},
            {"value_kt", type number}
        }
    ),

    // No silent failure: every row carries a value (the extractor writes no row for a blank cell).
    AssertEveryRowHasValue = if List.NonNullCount(Table.Column(SetColumnTypes, "value_kt")) = Table.RowCount(SetColumnTypes)
        then SetColumnTypes
        else error "stg_ioc_balance_versions: value_kt is null on at least one row",

    // The indicator is one of the four balance columns; anything else would silently vanish in the pivot of fact_balance.
    AssertIndicatorsKnown = if List.ContainsAll({"P", "I", "E", "C"}, List.Distinct(Table.Column(AssertEveryRowHasValue, "indicator")))
        then AssertEveryRowHasValue
        else error "stg_ioc_balance_versions: unknown indicator (expected P, I, E, C)",

    // Grain of the versions file: one value per source file x crop year x name x indicator. A duplicate here would double a total.
    AssertGrainIsUnique = if Table.RowCount(Table.Distinct(AssertIndicatorsKnown, {"source_file", "crop_year", "country_ioc", "indicator"})) = Table.RowCount(AssertIndicatorsKnown)
        then AssertIndicatorsKnown
        else error "stg_ioc_balance_versions: duplicate rows on (source_file, crop_year, country_ioc, indicator)"
in
    AssertGrainIsUnique
