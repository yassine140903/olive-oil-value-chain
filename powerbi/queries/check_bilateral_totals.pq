// check_bilateral_totals (D21): small QA table, one row per reporter x flow x heading x year of the bilateral mart.
// For each: the partner = World value against the sum over all real partners (self-trade included), and the difference.
// It reads stg_bilateral_all_rows, i.e. BEFORE the World and self-trade drops, so the comparison is exact.
// Expectation (see powerbi/expected_values.md): 509 rows, every difference is rounding only (below 0.01 USD).
// Loaded as a standalone table: no relationships. Query name in Power BI: check_bilateral_totals
let
    Source = stg_bilateral_all_rows,

    // Tolerance in USD for "consistent". Values are Comtrade dollars; rounding noise is far below 1 USD.
    ToleranceUsd = 1,

    // heading = first four characters of the commodity code: 150910 -> 1509, 151090 -> 1510, 1509R -> 1509.
    AddHeading = Table.AddColumn(Source, "heading", each Text.Start([commodity_code], 4), type text),

    // Split value into "World row" value and "real partner" value so the group step is a plain sum.
    AddWorldRowValue = Table.AddColumn(AddHeading, "world_row_value", each if [partner_code] = 0 then [value_usd] else null, type nullable number),
    AddPartnerRowValue = Table.AddColumn(AddWorldRowValue, "partner_row_value", each if [partner_code] <> 0 then [value_usd] else null, type nullable number),
    AddSelfTradeValue = Table.AddColumn(AddPartnerRowValue, "self_trade_row_value", each if [partner_code] <> 0 and [partner_code] = [reporter_code] then [value_usd] else null, type nullable number),

    GroupByReporterFlowHeadingYear = Table.Group(
        AddSelfTradeValue,
        {"reporter_code", "flow_code", "heading", "year"},
        {
            {"world_value_usd", each List.Sum([world_row_value]), type nullable number},
            {"partner_sum_usd", each List.Sum([partner_row_value]), type nullable number},
            {"self_trade_usd", each List.Sum([self_trade_row_value]), type nullable number},
            {"world_rows", each List.NonNullCount([world_row_value]), Int64.Type},
            {"partner_rows", each List.NonNullCount([partner_row_value]), Int64.Type}
        }
    ),

    // Null handling: a missing side counts as 0 in the difference, and has_* flags say which side is missing.
    ZeroIfNull = (v as nullable number) as number => if v = null then 0 else v,
    AddDifference = Table.AddColumn(GroupByReporterFlowHeadingYear, "difference_usd", each ZeroIfNull([world_value_usd]) - ZeroIfNull([partner_sum_usd]), type number),
    AddAbsDifference = Table.AddColumn(AddDifference, "abs_difference_usd", each Number.Abs([difference_usd]), type number),
    AddHasBothSides = Table.AddColumn(AddAbsDifference, "has_both_sides", each [world_rows] > 0 and [partner_rows] > 0, type logical),
    AddIsConsistent = Table.AddColumn(AddHasBothSides, "is_consistent", each [has_both_sides] and [abs_difference_usd] <= ToleranceUsd, type logical),

    // Readable reporter name next to the code.
    MergeReporterNames = Table.NestedJoin(AddIsConsistent, {"reporter_code"}, dim_country, {"code"}, "reporter_match", JoinKind.LeftOuter),
    ExpandReporterLabel = Table.ExpandTableColumn(MergeReporterNames, "reporter_match", {"display_label"}, {"reporter_label"}),

    ReorderColumns = Table.ReorderColumns(
        ExpandReporterLabel,
        {"reporter_code", "reporter_label", "flow_code", "heading", "year", "world_value_usd", "partner_sum_usd", "difference_usd",
         "abs_difference_usd", "self_trade_usd", "world_rows", "partner_rows", "has_both_sides", "is_consistent"}
    ),
    SortWorstFirst = Table.Sort(ReorderColumns, {{"abs_difference_usd", Order.Descending}})
in
    SortWorstFirst
