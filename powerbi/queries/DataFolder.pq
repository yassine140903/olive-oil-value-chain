// DataFolder: text parameter, the folder that holds the Parquet marts.
// How to create it (two ways, same result):
//   A) Home > Transform data > Manage Parameters > New Parameter. Name = DataFolder, Type = Text,
//      Suggested Values = Any value, Current Value = the folder path below (trailing backslash optional).
//   B) Home > Transform data > New Source > Blank Query > Advanced Editor, paste the single line below
//      (only the line, not these comments), Done, rename the query to DataFolder. Power BI turns it into
//      a parameter because of the metadata record.
// On another machine: Transform data > Edit parameters > change the path. Nothing else needs to change.
"C:\Users\benje\Iter\olive-oil-value-chain\data\marts\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]
