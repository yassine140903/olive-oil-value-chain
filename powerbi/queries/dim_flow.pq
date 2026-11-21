// dim_flow (D7): import / export only. Re-exports are not a flow here (they are part of exports, never added to them).
// Source: data/marts/dim_flow.parquet (2 rows). The page filter flow_code = "X" uses this table (D20).
// Query name in Power BI: dim_flow
let
    FilePath = Text.TrimEnd(DataFolder, {"\", "/"}) & "\dim_flow.parquet",
    ParquetSource = Parquet.Document(File.Contents(FilePath)),

    SetColumnTypes = Table.TransformColumnTypes(ParquetSource, {{"flow_code", type text}, {"flow_name", type text}}),

    // Custom column: exports are valued FOB, imports CIF, so the two never match (D20). Shown in tooltips and footnotes.
    AddValuationBasis = Table.AddColumn(SetColumnTypes, "valuation_basis", each if [flow_code] = "X" then "FOB" else "CIF", type text)
in
    AddValuationBasis
