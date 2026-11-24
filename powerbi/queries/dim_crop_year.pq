// dim_crop_year (D25, D26): the IOC crop-year dimension, built here (not in dbt). One row per crop year 2012/13 to 2025/26.
// An olive oil crop year runs from 1 October to 30 September (all 12 IOC tables say so, 2020/21 to 2025/26; the brief's claim of a
// boundary change for 2022/23 is wrong, D26). It is NOT linked to dim_year (calendar year): the Comtrade facts and the IOC fact are
// joined by the reconciliation measure, not by a relationship. fact_balance[crop_year] relates to dim_crop_year[crop_year].
// is_estimate = TRUE for 2025/26 (IOC estimate): left out of volatility and gauge, greyed in the matrix.
// Query name in Power BI: dim_crop_year
let
    FirstStartYear = 2012,
    LastStartYear = 2025,
    LastNonEstimateStartYear = 2024,

    StartYears = List.Numbers(FirstStartYear, LastStartYear - FirstStartYear + 1),
    StartYearTable = Table.FromList(StartYears, Splitter.SplitByNothing(), {"start_year"}, null, ExtraValues.Error),
    SetColumnTypes = Table.TransformColumnTypes(StartYearTable, {{"start_year", Int64.Type}}),

    // Key and label. The key matches fact_balance[crop_year] exactly: "2023/24" (second part = last two digits of the next year).
    AddCropYear = Table.AddColumn(
        SetColumnTypes,
        "crop_year",
        each Text.From([start_year]) & "/" & Text.PadStart(Text.From(Number.Mod([start_year] + 1, 100)), 2, "0"),
        type text
    ),
    AddIsEstimate = Table.AddColumn(AddCropYear, "is_estimate", each [start_year] > LastNonEstimateStartYear, type logical),
    // Axis label: the estimate carries an asterisk that the page footnote explains.
    AddCropYearLabel = Table.AddColumn(AddIsEstimate, "crop_year_label", each [crop_year] & (if [is_estimate] then "*" else ""), type text),

    // Dates of the crop year: 1 October of the start year to 30 September of the next year.
    AddStartDate = Table.AddColumn(AddCropYearLabel, "start_date", each #date([start_year], 10, 1), type date),
    AddEndDate = Table.AddColumn(AddStartDate, "end_date", each #date([start_year] + 1, 9, 30), type date),

    // Sort key: "Sort by column" for crop_year_label (alphabetical order would be right here too, the key makes it explicit).
    AddSortKey = Table.AddColumn(AddEndDate, "sort_key", each [start_year], Int64.Type),

    ReorderColumns = Table.ReorderColumns(
        AddSortKey,
        {"crop_year", "crop_year_label", "start_year", "start_date", "end_date", "sort_key", "is_estimate"}
    ),

    // The key is what the fact joins on: check it is unique before loading.
    AssertCropYearIsUnique = if Table.RowCount(Table.Distinct(ReorderColumns, {"crop_year"})) = Table.RowCount(ReorderColumns)
        then ReorderColumns
        else error "dim_crop_year: duplicate crop_year"
in
    AssertCropYearIsUnique
