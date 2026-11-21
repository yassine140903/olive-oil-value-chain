// dim_year (D14, D21): the time dimension, year grain, built here (not in dbt) so the work is visible in Power Query.
// 2012-2025, with is_incomplete = TRUE for 2025 (98 reporters against 119 in 2023, D20). One row per year; both facts join on year.
// Query name in Power BI: dim_year
let
    FirstYear = 2012,
    LastYear = 2025,
    LastCompleteYear = 2024,

    YearList = List.Numbers(FirstYear, LastYear - FirstYear + 1),
    YearTable = Table.FromList(YearList, Splitter.SplitByNothing(), {"year"}, null, ExtraValues.Error),
    SetColumnTypes = Table.TransformColumnTypes(YearTable, {{"year", Int64.Type}}),

    // Custom columns.
    AddIsIncomplete = Table.AddColumn(SetColumnTypes, "is_incomplete", each [year] > LastCompleteYear, type logical),
    // Axis label: the incomplete year carries an asterisk that the footnote explains.
    AddYearLabel = Table.AddColumn(AddIsIncomplete, "year_label", each Text.From([year]) & (if [is_incomplete] then "*" else ""), type text),
    AddYearStatus = Table.AddColumn(AddYearLabel, "year_status", each if [is_incomplete] then "Incomplete (reports still arriving)" else "Complete", type text)
in
    AddYearStatus
