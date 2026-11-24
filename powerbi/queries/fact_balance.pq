// fact_balance (D26): the IOC olive oil balance, grain = one row per country (or EU / World / residual group) x crop year.
// Built from stg_ioc_balance_versions (every published version) with named steps, in this order:
//   1. MAP the names to dim_country codes (ioc_country_map). A name with no entry STOPS the refresh (no silent drop).
//   2. DROP the PDF residual "Other countries": HO-W lists those countries in detail (as "Other producing countries" and "Other
//      non-producing countries" plus single countries), so keeping the PDF residual would count them twice. Guard: HO-W must cover
//      every crop year that has such a residual row.
//   3. KEEP THE NEWEST VERSION per country x crop year (this is the deduplication, brief 7.1 / 7.6). Newest = latest published_date;
//      on a tie the lower source_priority wins, i.e. HO-W.xls beats PDF 122 (both published 2025-12-19). The whole row of the winning
//      file is kept, so one row never mixes two files; a blank cell of the winning file stays blank (blank is not zero).
//   4. PIVOT the four indicators to columns (kt), add kg columns (1 kt = 1,000,000 kg), flag the World total and the EU row.
//   5. GUARDS: unique grain, crop years known to dim_crop_year, estimates only in estimate years, one World row per crop year.
// Rows are NOT additive across entity_type: "country" rows are the listed countries, "eu" is the IOC's own EU row (its members are not
// listed and it is never added to countries), "world" is the total (is_total = TRUE), "group" are residual lines with no country code.
// DAX (measures.dax section 10) sums "country" rows only when more than one row is in view.
// Relationships: fact_balance[country_code] -> dim_country[code] (many to one, groups have a blank code);
//                fact_balance[crop_year] -> dim_crop_year[crop_year] (many to one). No link to dim_year (calendar years).
// Query name in Power BI: fact_balance
let
    Source = stg_ioc_balance_versions,

    // 1. Map the names. entity_type is null for a name that is not in the map.
    MergeNameMap = Table.NestedJoin(Source, {"country_ioc"}, ioc_country_map, {"country_ioc"}, "map_match", JoinKind.LeftOuter),
    ExpandNameMap = Table.ExpandTableColumn(MergeNameMap, "map_match", {"country_code", "entity_type"}, {"country_code", "entity_type"}),
    // Expanding a join drops the column types to "any" (Power BI would load them as text): set them back.
    SetMapColumnTypes = Table.TransformColumnTypes(ExpandNameMap, {{"country_code", Int64.Type}, {"entity_type", type text}}),
    UnmappedNames = List.Distinct(Table.Column(Table.SelectRows(SetMapColumnTypes, each [entity_type] = null), "country_ioc")),
    AssertAllNamesMapped = if List.Count(UnmappedNames) = 0
        then SetMapColumnTypes
        else error "fact_balance: names with no entry in ioc_country_map: " & Text.Combine(UnmappedNames, ", "),

    // 2. Drop the PDF residual. Guard first: every crop year with a residual row must also be in HO-W.xls.
    ResidualCropYears = List.Distinct(Table.Column(Table.SelectRows(AssertAllNamesMapped, each [country_ioc] = "Other countries"), "crop_year")),
    HowCropYears = List.Distinct(Table.Column(Table.SelectRows(AssertAllNamesMapped, each [source_file] = "HO-W.xls"), "crop_year")),
    AssertResidualCoveredByHow = if List.ContainsAll(HowCropYears, ResidualCropYears)
        then AssertAllNamesMapped
        else error "fact_balance: a PDF residual row has a crop year that HO-W.xls does not cover, so dropping it would lose data",
    DropPdfResidual = Table.SelectRows(AssertResidualCoveredByHow, each [country_ioc] <> "Other countries"),

    // 3. Newest version per country x crop year. version_rank is one number: the publication date (as a day number) times 10, plus
    //    (9 - source_priority), so a later date always wins and on the same date the lower priority number (HO-W = 1) wins.
    AddVersionRank = Table.AddColumn(DropPdfResidual, "version_rank", each Number.From([published_date]) * 10 + (9 - [source_priority]), Int64.Type),
    NewestRankPerKey = Table.Group(AddVersionRank, {"country_ioc", "crop_year"}, {{"newest_rank", each List.Max([version_rank]), Int64.Type}}),
    JoinNewestVersion = Table.NestedJoin(
        AddVersionRank, {"country_ioc", "crop_year", "version_rank"},
        NewestRankPerKey, {"country_ioc", "crop_year", "newest_rank"},
        "newest_match", JoinKind.Inner
    ),
    KeepNewestVersion = Table.RemoveColumns(JoinNewestVersion, {"newest_match", "version_rank", "source_priority"}),

    // After the newest rule each country x crop year x indicator must be there once (the pivot would fail on a duplicate anyway).
    AssertOneVersionLeft = if Table.RowCount(Table.Distinct(KeepNewestVersion, {"country_ioc", "crop_year", "indicator"})) = Table.RowCount(KeepNewestVersion)
        then KeepNewestVersion
        else error "fact_balance: two versions left for the same country, crop year and indicator",

    // 4. Pivot: one column per indicator, kt. A cell the winning file leaves blank has no row, so it becomes null here.
    PivotIndicators = Table.Pivot(AssertOneVersionLeft, {"P", "I", "E", "C"}, "indicator", "value_kt"),
    RenameIndicators = Table.RenameColumns(
        PivotIndicators,
        {{"P", "production_kt"}, {"I", "imports_kt"}, {"E", "exports_kt"}, {"C", "consumption_kt"}}
    ),
    SetKtTypes = Table.TransformColumnTypes(
        RenameIndicators,
        {{"production_kt", type number}, {"imports_kt", type number}, {"exports_kt", type number}, {"consumption_kt", type number}}
    ),

    // Kilogram columns (1 kt = 1,000 tonnes = 1,000,000 kg), so the balance can sit next to Comtrade weights. null stays null.
    KtToKg = (kt as nullable number) as nullable number => if kt = null then null else kt * 1000000,
    AddProductionKg = Table.AddColumn(SetKtTypes, "production_kg", each KtToKg([production_kt]), type nullable number),
    AddImportsKg = Table.AddColumn(AddProductionKg, "imports_kg", each KtToKg([imports_kt]), type nullable number),
    AddExportsKg = Table.AddColumn(AddImportsKg, "exports_kg", each KtToKg([exports_kt]), type nullable number),
    AddConsumptionKg = Table.AddColumn(AddExportsKg, "consumption_kg", each KtToKg([consumption_kt]), type nullable number),

    // Flags. is_total: the World row (never add it to countries). is_eu_aggregate: the IOC's EU row (extra-EU trade only; never add it to members).
    AddIsTotal = Table.AddColumn(AddConsumptionKg, "is_total", each [entity_type] = "world", type logical),
    AddIsEuAggregate = Table.AddColumn(AddIsTotal, "is_eu_aggregate", each [entity_type] = "eu", type logical),

    // 5. Guards.
    AssertGrainIsUnique = if Table.RowCount(Table.Distinct(AddIsEuAggregate, {"country_ioc", "crop_year"})) = Table.RowCount(AddIsEuAggregate)
        then AddIsEuAggregate
        else error "fact_balance: duplicate rows on (country_ioc, crop_year)",
    FactCropYears = List.Distinct(Table.Column(AssertGrainIsUnique, "crop_year")),
    AssertCropYearsKnown = if List.ContainsAll(Table.Column(dim_crop_year, "crop_year"), FactCropYears)
        then AssertGrainIsUnique
        else error "fact_balance: a crop year of the facts is missing from dim_crop_year (extend FirstStartYear / LastStartYear there)",
    EstimateCropYears = Table.Column(Table.SelectRows(dim_crop_year, each [is_estimate]), "crop_year"),
    EstimatedStatusCropYears = List.Distinct(Table.Column(Table.SelectRows(AssertCropYearsKnown, each [status] = "Estimated"), "crop_year")),
    AssertEstimatesAreFlagged = if List.ContainsAll(EstimateCropYears, EstimatedStatusCropYears)
        then AssertCropYearsKnown
        else error "fact_balance: a crop year with status Estimated is not flagged is_estimate in dim_crop_year",
    AssertOneWorldRowPerCropYear = if Table.RowCount(Table.SelectRows(AssertEstimatesAreFlagged, each [is_total])) = List.Count(FactCropYears)
        then AssertEstimatesAreFlagged
        else error "fact_balance: expected exactly one World row (is_total) per crop year",

    ReorderColumns = Table.ReorderColumns(
        AssertOneWorldRowPerCropYear,
        {"crop_year", "country_code", "country_ioc", "entity_type", "is_total", "is_eu_aggregate", "status", "source_file", "published_date",
         "production_kt", "imports_kt", "exports_kt", "consumption_kt", "production_kg", "imports_kg", "exports_kg", "consumption_kg"}
    ),
    SortByCropYear = Table.Sort(ReorderColumns, {{"crop_year", Order.Ascending}, {"country_ioc", Order.Ascending}})
in
    SortByCropYear
