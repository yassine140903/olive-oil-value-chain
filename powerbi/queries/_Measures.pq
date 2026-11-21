// _Measures: an empty table that only holds the DAX measures (powerbi/measures.dax).
// Create it: Home > Transform data > New Source > Blank Query > Advanced Editor, paste, Done, rename to _Measures.
// After loading, hide its one column (Model view > select the column > Hidden): the table then shows the calculator icon.
// Query name in Power BI: _Measures
let
    Source = #table(type table [placeholder = Int64.Type], {{1}})
in
    Source
