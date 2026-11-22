# Build guide: Power BI v1, global page (M3)

You build the `.pbix` by hand in Power BI Desktop. This guide assumes you have **never opened Power BI Desktop before**. Every
action is one numbered step. Everything you paste is in this folder. The numbers to check against are in `expected_values.md`.
Decisions behind each choice: `DECISIONS.md` D7, D8, D9, D12, D14-D23.

```
powerbi/
  queries/    Power Query M, one file per query (you paste each into the Advanced Editor)
  measures.dax  all DAX measures, with comments (you paste one block at a time)
  expected_values.md   numbers each visual must show (generated)
  reference/expected.sql, run_expected.py   how those numbers were computed (DuckDB, no DAX)
```

**How to use this guide.** Do the parts in order. Each part ends with a **CHECKPOINT**: what you must see before you go on. If you
are stuck, say "stuck at 3.4" (part 3, step 3.4) and see Part 12 for what to send.

---

## Table of contents

- [Part 0. Install Power BI Desktop, tour of the window, glossary](#part-0-install-power-bi-desktop-tour-of-the-window-glossary)
  - 0.1 Install, 0.2 First launch, 0.3 The main window, 0.4 Power Query Editor, 0.5 English and French labels, 0.6 Glossary, 0.7 Five habits
- [Part 1. Prepare: data files, new report, options, first save](#part-1-prepare-data-files-new-report-options-first-save)
- [Part 2. Create the `DataFolder` parameter](#part-2-create-the-datafolder-parameter)
- [Part 3. Paste the queries (graded Power Query work)](#part-3-paste-the-queries-graded-power-query-work)
  - 3.1 The recipe you repeat, 3.2 to 3.12 one query each (3.2 DataFolder, 3.3 dim_country, 3.4 dim_partner, 3.5 dim_commodity, 3.6 dim_flow, 3.7 dim_year, 3.8 fact_trade_world, 3.9 stg_bilateral_all_rows, 3.10 fact_trade_bilateral, 3.11 check_bilateral_totals, 3.12 _Measures), 3.13 Reference lists, 3.14 Guard messages and privacy levels
- [Part 4. Close & Apply and check the tables](#part-4-close--apply-and-check-the-tables)
- [Part 5. Model: columns, hiding, relationships](#part-5-model-columns-hiding-relationships)
  - 5.1 Column settings, 5.2 Hide columns, 5.3 Delete automatic relationships, 5.4 Create the nine relationships
- [Part 6. Measures (DAX)](#part-6-measures-dax)
  - 6.1 Create the `_Measures` table check, 6.2 Add ONE measure, 6.3 The 34 measures in order, 6.4 Formats and display folders, 6.5 Quick test
- [Part 7. Page 1: set up the page and the page filters](#part-7-page-1-set-up-the-page-and-the-page-filters)
- [Part 8. Page 1: the visuals](#part-8-page-1-the-visuals)
  - 8.0 Recipes, 8.1 Title, 8.2 Year slicer, 8.3 to 8.6 Cards C1 to C4, 8.7 V1, 8.8 V2, 8.9 V3, 8.10 V4 map, 8.11 V5, 8.12 Q, 8.13 F, 8.14 Incomplete year checklist
- [Part 9. Verify against the expected values](#part-9-verify-against-the-expected-values)
- [Part 10. Save and submit](#part-10-save-and-submit)
- [Part 11. What is graded here and what to say](#part-11-what-is-graded-here-and-what-to-say-brief-71-72-73-76)
- [Part 12. If you are stuck, send Claude this](#part-12-if-you-are-stuck-send-claude-this)

---

## Part 0. Install Power BI Desktop, tour of the window, glossary

### 0.1 Install

Power BI Desktop is free and runs on Windows only (you have Windows 11, so it is fine). You do **not** need a Power BI account or
a work/school email to build and save a `.pbix` file. Pick ONE of the two ways.

**Way A: Microsoft Store (easiest, updates itself)**

1. Click the Windows Start button, type `Microsoft Store`, press Enter.
2. In the Store search box at the top, type `Power BI Desktop`, press Enter.
3. Click the result named **Power BI Desktop** (publisher Microsoft Corporation).
4. Click **Get** (or **Install**). Wait until the button says **Open**. This can take several minutes.

**Way B: download page**

1. Open a browser and go to the Microsoft Power BI Desktop download page (search the web for "Download Power BI Desktop" and
   take the link on microsoft.com).
2. Click **Download** (or **Download or language options**), tick `PBIDesktopSetup_x64.exe`, click **Next**.
3. When the download ends, double-click the `.exe` in your Downloads folder. Accept the Windows prompt ("Do you want to allow
   this app to make changes?": Yes).
4. Follow the installer: language, Next, accept the licence terms, Install, Finish. Leave "Launch Power BI Desktop" ticked.

Either way you need a release from 2024 or later. Parquet files are supported out of the box (no extra connector).

### 0.2 First launch

1. Start Power BI Desktop (Start menu > type `Power BI Desktop` > Enter).
2. A splash screen or welcome window may appear. It may offer "Sign in", "Get data", "Blank report" (Rapport vide), news,
   or a survey. **Close the sign-in prompt** (click the X, or "Already have an account? Sign in" can be ignored). You do not need to sign in.
3. If the window asks to choose a data source or shows a "Get started" panel, close it with the X in its corner.
4. You now see an empty white page with a ribbon (menu bar with buttons) at the top. This is your blank report.
5. If a yellow bar at the top says an update is available, ignore it for now. Do not update in the middle of this build.

### 0.3 The main window (Report view)

Look at the window. From top to bottom and left to right:

- **Title bar** (very top): the file name ("Untitled") and the **Save** icon (a floppy disk, Enregistrer).
- **Ribbon**: the row of tabs **File** (Fichier), **Home** (Accueil), **Insert** (Insérer), **Modeling** (Modélisation), **View**
  (Affichage), **Help** (Aide). Each tab shows a row of buttons below it. Extra tabs appear only when you select something
  (for example **Format**, **Column tools**, **Measure tools**). Some Power BI releases move buttons between tabs: if a button
  is not where this guide says, look at the neighbouring tabs, or use the small search box at the top of the window ("Search" / "Tell me").
- **Left edge, three icons (the three views).** Hover over each to see its name:
  1. top icon, a small bar chart: **Report view** (Affichage Rapport). This is where you draw the page. You start here.
  2. second icon, a small table: **Table view** (also called Data view; Affichage Tableau / Données). Shows the rows of one table.
  3. third icon, three small linked boxes: **Model view** (Affichage Modèle). Shows tables as boxes with relationship lines.
  (French labels for the three views may differ slightly: use the icons.)
- **Canvas** (the big white area in the middle): the page you draw visuals on. Tabs for pages are at the very bottom
  (**Page 1** and a **+** button).
- **Right edge, panes** (Report view). Three panes, each can be collapsed with the small arrow at its top corner:
  - **Filters** (Filtres): filters on the page or on one visual.
  - **Visualizations** (Visualisations): the grid of chart icons, the field "wells" (empty boxes called X-axis, Values...),
    and two tabs for the selected visual: **Build visual** (the bar-chart icon, Créer un visuel) and **Format visual** (the
    paintbrush icon, Mettre en forme le visuel). When nothing is selected the second icon is **Format page**.
  - **Data** (Données): the list of your tables and their columns and measures. Click the small arrow beside a table name to expand it.
    (If you do not see a pane: ribbon **View** > tick **Filters**, **Visualizations**, **Data**.)
- **Bottom-left status bar** (in Table view): shows "Table: name (N rows)". We use it to check row counts.

### 0.4 Power Query Editor (a separate window)

Power Query is the part of Power BI that loads and cleans data. It opens in **its own window**, on top of the main window.

1. In the main window: ribbon **Home** > **Transform data** (Transformer les données). A new window opens. Its title is "Power Query Editor".
2. Look at it:
   - **Queries pane** (Requêtes) on the left: one entry per query (table). You click one to see it.
   - **Preview grid** in the middle: the first rows of the selected query.
   - **Formula bar** under the ribbon: the M formula of the selected step.
   - **Query Settings** pane (Paramètres de la requête) on the right: the **Name** of the query and the list **APPLIED STEPS**
     (Étapes appliquées): every transformation, in order. Clicking a step shows the data as it was at that step.
   - **Status bar** (bottom-left): number of columns and rows of the preview. Warning: for big tables it only profiles the first
     1,000 rows. We therefore check big row counts in Part 4 (Table view), not here.
3. The Power Query ribbon has its own **Home** tab (New Source, Advanced Editor, Manage Parameters, **Close & Apply**).
4. **Close & Apply** (Fermer et appliquer), top-left, closes this window and loads the data into the model. Until you click it,
   nothing you did in Power Query reaches the report.
5. Beginner trap: in the preview grid, the small arrow in each column header is a filter. **Do not click it**: it adds a step
   to the query and changes the data. If you add a step by mistake, click the **X** next to that step in APPLIED STEPS to delete it.

### 0.5 English and French labels

Your Power BI may be in French. This guide writes names in English, with the French label in brackets the first time it
appears, like **Home > Transform data** (Accueil > Transformer les données). Where I am not sure of the French label I write
"(French label may differ)". In that case look for the same icon or the nearest word, or hover to read the tooltip. The visual
and pane icons look the same in every language.

To switch Power BI to English if you prefer: File > Options and settings > Options > Regional Settings (Paramètres régionaux),
choose the language, restart. Optional: the guide works in both.

### 0.6 Glossary

| Word | Meaning |
|---|---|
| **Query** | A recipe that loads data and cleans it. In Power Query. Each query becomes one table. |
| **Applied step** | One line of a query's recipe (e.g. "DropWorldPartnerRows"). They run top to bottom. |
| **Table** | Rows and columns, shown in the **Data** pane. |
| **Column** | One field of a table (e.g. `year`). |
| **Measure** | A formula written in DAX (e.g. `Value USD = SUM(...)`). It is recomputed for whatever is selected on the page. It is not a column and has no rows. |
| **Relationship** | A link between two tables on a key column (e.g. `fact_trade_world[year]` to `dim_year[year]`). It lets a filter on one table filter the other. |
| **Fact table** | The big table of numbers (trade values). **Dimension table** ("dim_"): the small lookup tables (country, year...). |
| **Visual** | One chart, card, table or map on the page. |
| **Page filter** | A filter applied to every visual on the page. Set in the Filters pane under "Filters on this page". |
| **Slicer** | A visual that is a clickable filter (we use year tiles). |
| **Refresh** | Reload the data from the Parquet files and re-run every query. |
| **Parameter** | A named value (here `DataFolder`, the folder path) that queries read. |
| **Well** | A drop box in the Visualizations pane (e.g. "X-axis", "Values", "Tooltips"). You drag a field into it. |
| **Cardinality** | In a relationship: how many rows on each side. Ours are "many to one" (many fact rows, one dimension row). |
| **Cross-filter direction** | Which way filters flow through a relationship. Ours: **Single**, from the dimension to the fact. |

### 0.7 Five habits that save you from most problems

1. **Save often** (Ctrl+S). After every part, save a numbered copy (Part 10).
2. **One thing at a time**, and read the **CHECKPOINT** before going on.
3. **Paste exactly** what the guide says. Do not retype long text.
4. **Names are exact** (queries, tables, measures): `dim_country`, not `Dim_Country` or `dim country`.
5. If something goes wrong, press **Ctrl+Z** (undo) in the main window, or delete the last step in Power Query. Do not guess.

---

## Part 1. Prepare: data files, new report, options, first save

### 1.1 Check that the data files exist

1. Open File Explorer (Windows key + E).
2. Go to `C:\Users\benje\Iter\olive-oil-value-chain\data\marts\`.
3. You must see five files: `fact_trade_world.parquet`, `fact_trade_bilateral.parquet`, `dim_country.parquet`,
   `dim_commodity.parquet`, `dim_flow.parquet`.
4. If they are missing, open a terminal in the repo folder and run `uv run python -m oliveoil.build`, then look again.

### 1.2 Start a blank report

1. In Power BI Desktop, if you are on a splash screen, click **Blank report** (Rapport vide). Otherwise you already have one.

### 1.3 Turn off automatic relationships (important)

If you skip this, Power BI links tables by itself (for example `dim_country[code]` to `dim_partner[code]`), and that is wrong
for this model.

1. Click **File** (Fichier) in the top-left. A menu opens on the left.
2. Click **Options and settings** (Options et paramètres), then **Options**. A window "Options" opens.
3. In the list on the left, under **CURRENT FILE** (the group, not "GLOBAL"; French label may differ, look for "Fichier actuel" or similar),
   click **Data Load** (Chargement des données).
4. Find the checkbox **Autodetect new relationships after data is loaded** (Détecter automatiquement les nouvelles relations...) and **untick** it.
5. Click **OK**. (If a warning about pending changes appears, click OK/Close.)

### 1.4 Save the empty file now

1. **File** > **Save as** (Enregistrer sous). A file window opens. (If it asks to "Save" only, same thing.)
2. Navigate to `C:\Users\benje\Iter\olive-oil-value-chain\powerbi\`.
3. File name: `olive_oil_trade_v1`. The type is "Power BI files (*.pbix)".
4. Click **Save** (Enregistrer). The title bar now shows `olive_oil_trade_v1`.
5. The repo `.gitignore` contains `*.pbix`, so git never sees this file (D10). Check once: open a terminal in the repo and run
   `git status`. The `.pbix` must **not** be listed. (If you prefer to keep the file outside the repo, for example in `C:\Users\benje\Documents\PowerBI\`,
   that is fine too: only `DataFolder` must point to the marts when you refresh.)

**CHECKPOINT 1.** The title bar shows `olive_oil_trade_v1`, the report is empty, and `git status` does not list a `.pbix`.
If the "Autodetect" box was already unticked, fine. If you are unsure whether the option was saved, redo 1.3.

---

## Part 2. Create the `DataFolder` parameter

The queries read the Parquet files through one text parameter, so the report refreshes on another machine by changing one value.

**First, get the exact path.**

1. In File Explorer, go to `C:\Users\benje\Iter\olive-oil-value-chain\data\marts\` (this is the folder with the five `.parquet` files).
2. Click once in the **address bar** at the top of the File Explorer window (the white box with the path). It turns into plain text.
3. Press **Ctrl+C** to copy it. (Or just type it as below.)
4. The path is: `C:\Users\benje\Iter\olive-oil-value-chain\data\marts`. Put a **backslash `\` at the end**: `C:\Users\benje\Iter\olive-oil-value-chain\data\marts\`.
   (The queries strip and re-add the backslash, so with or without also works, but write it with, to be safe.)

**Then, create the parameter.**

1. In Power BI Desktop, ribbon **Home** (Accueil) > **Transform data** (Transformer les données). Power Query Editor opens (Part 0.4).
2. In the Power Query Editor ribbon, **Home** tab, click **Manage Parameters** (Gérer les paramètres). A small menu opens under it.
   (Click the text/arrow part, not only the icon.)
3. Click **New Parameter** (Nouveau paramètre). A window "Parameters" opens.
4. In **Name**, type exactly `DataFolder` (capital D and F, no space).
5. Leave **Description** empty. Leave **Required** ticked.
6. In **Type**, choose **Text** from the dropdown.
7. In **Suggested Values**, choose **Any value**.
8. In **Current Value**, paste (Ctrl+V) or type `C:\Users\benje\Iter\olive-oil-value-chain\data\marts\`. No quotation marks.
9. Click **OK**.
10. `DataFolder` appears in the Queries pane (left) with a special icon (a small parameter symbol). Click it: the preview shows the
    path.

(Alternative, same result: paste the single line in `queries/DataFolder.pq` into a blank query, see Part 3.1 recipe. Do not do both.)

**CHECKPOINT 2.** The Queries pane lists `DataFolder`, and clicking it shows your path.
- If you do not see the Queries pane: ribbon **View** (Affichage) > **Queries pane** (or "Show Queries Pane").
- If a later query says "file not found", the path or backslash is wrong. See Part 3.14.

---

## Part 3. Paste the queries (graded Power Query work)

You stay in the Power Query Editor for this whole part. Keep the **order**: later queries use earlier ones.

| # | File | Query name (exact) | Load? | Notes |
|---|---|---|---|---|
| 1 | `DataFolder.pq` | `DataFolder` | parameter | already done in Part 2 |
| 2 | `dim_country.pq` | `dim_country` | yes | display_label, is_eu, Taiwan |
| 3 | `dim_partner.pq` | `dim_partner` | yes | **right-click `dim_country` > Reference**, rename the new query. Do not paste. |
| 4 | `dim_commodity.pq` | `dim_commodity` | yes | |
| 5 | `dim_flow.pq` | `dim_flow` | yes | |
| 6 | `dim_year.pq` | `dim_year` | yes | built in M, 2012-2025 |
| 7 | `fact_trade_world.pq` | `fact_trade_world` | yes | |
| 8 | `stg_bilateral_all_rows.pq` | `stg_bilateral_all_rows` | **no** | right-click > untick **Enable load** |
| 9 | `fact_trade_bilateral.pq` | `fact_trade_bilateral` | yes | the two named drop steps |
| 10 | `check_bilateral_totals.pq` | `check_bilateral_totals` | yes | QA table, no relationships |
| 11 | `_Measures.pq` | `_Measures` | yes | holds the DAX measures |

### 3.1 The recipe you repeat for each pasted query ("Recipe P")

You will follow this 12-step recipe for queries 2, 4, 5, 6, 7, 8, 9, 10, 11 (not for 3, which is a Reference). Below, 3.2 to 3.12
only tell you the file, the name, and what to check.

1. In File Explorer, open `C:\Users\benje\Iter\olive-oil-value-chain\powerbi\queries\`.
2. Right-click the `.pq` file you need > **Open with** > **Notepad** (or open it in VS Code).
3. In Notepad press **Ctrl+A** (select all), then **Ctrl+C** (copy). Leave Notepad open or close it.
4. Switch back to the Power Query Editor window (click it in the taskbar).
5. Ribbon **Home** > **New Source** (Nouvelle source) > **Blank Query** (Requête vide). If "Blank Query" is not in the short list,
   click **More...** (Plus...), type `Blank` in the search box, double-click **Blank Query**.
6. A new query called `Query1` (or `Query2`...) appears in the Queries pane and is selected.
7. Ribbon **Home** > **Advanced Editor** (Éditeur avancé). A window "Advanced Editor" opens, containing a few default lines (`let Source = "" in Source`).
8. Click inside the text area, press **Ctrl+A**, press **Delete**. The text area is now empty.
9. Press **Ctrl+V**. The whole file appears. The first lines start with `//`: those are comments, they are fine.
10. Look at the bottom-left of the window: it must say **No syntax errors have been detected** with a green tick. Then click **Done**
    (Terminé). (If it shows a red message, see "If instead you see" below.)
11. Rename the query: in the Queries pane right-click the new query > **Rename** (Renommer), type the exact name from the table,
    press **Enter**. (Shortcut: select the query and press F2. Or type it in the **Name** box of the Query Settings pane on the right.)
12. Look at the preview and the APPLIED STEPS list: you should see a table of data and several steps, no red error. Then do the check for that query.

**If instead you see (any recipe step):**
- *A yellow bar "Please specify how to connect" or "Edit Credentials" or a permission prompt:* click **Continue** / **Edit Permissions** and
  accept the default (these are local files). If it insists on a "privacy level", see 3.14.
- *"Expression.Error: The name 'dim_country' wasn't recognized. Make sure it's spelled right":* the earlier query that this one needs is
  missing, misnamed, or was created after this one. In the Queries pane check the exact spelling and order, rename it, then select the
  failing query and click ribbon **Home** > **Refresh Preview** (Actualiser l'aperçu). The same message with `DataFolder` means Part 2 is missing or misnamed.
- *"DataSource.Error: Could not find file ...", or "The system cannot find the path":* the `DataFolder` value is wrong. See 3.14.
- *"Expression.Error: The column 'xyz' of the table wasn't found":* the Parquet file has different columns from what the query expects.
  Re-run `uv run python -m oliveoil.build` and refresh. If it persists, send Claude the message.
- *"DataFormat.Error: We couldn't convert to Number" (or another type error on a column):* the file holds a type the step `SetColumnTypes` does not
  expect. Click the failing step name in APPLIED STEPS, note which column, and send Claude the message. Do not delete the step.
- *"Expression.SyntaxError":* the paste is incomplete or doubled. Open Advanced Editor, **Ctrl+A**, **Delete**, copy the file again from Notepad, and paste again.
- *The query was pasted into the wrong blank query:* open its Advanced Editor and replace the content.

### 3.2 `DataFolder` (query 1, already done)

1. Nothing to paste: you created it in Part 2. In the Queries pane click `DataFolder`: the preview shows your path. Go on to 3.3.

### 3.3 `dim_country` (query 2)

1. Recipe P with file `dim_country.pq`, name `dim_country`.
2. Check in APPLIED STEPS: steps include `SetColumnTypes`, `TrimText`, `EmptyIso3ToNull`, `LabelOverrides`, `MergeLabelOverrides`,
   `ExpandOverrideLabel`, `AddDisplayLabel`, `FixTaiwanIso3`, `AddIsEu`, `AssertEu27Complete`, `AssertCodeIsUnique`, `SortByCode`.
   The last step shows columns `code, iso3, name, name_source, display_label, is_eu`.
3. Expected 269 rows (checked in Part 4).

### 3.4 `dim_partner` (query 3, a Reference, not a paste)

1. In the Queries pane right-click `dim_country` > **Reference** (Référence). A new query called `dim_country (2)` appears.
2. Right-click it > **Rename** > type `dim_partner` > Enter.
3. Check: select `dim_partner` and click **Advanced Editor**: it must show only `let Source = dim_country in Source` (three short lines).
   Click **Cancel** (Annuler) to close. Do not paste anything here.
4. Why: Power BI allows one active relationship between two tables, and the bilateral fact needs both the exporter name and the
   destination name. So the destination gets its own copy of the country table (D21).

### 3.5 `dim_commodity` (query 4)

1. Recipe P with `dim_commodity.pq`, name `dim_commodity`.
2. Check: 10 rows, columns include `commodity_code, heading, grade_group, grade, hs6_description, classification_vintages, is_hs4_remainder, commodity_label, grade_group_sort`.

### 3.6 `dim_flow` (query 5)

1. Recipe P with `dim_flow.pq`, name `dim_flow`.
2. Check: 2 rows (M and X), columns `flow_code, flow_name, valuation_basis` (X is FOB, M is CIF).

### 3.7 `dim_year` (query 6)

1. Recipe P with `dim_year.pq`, name `dim_year`.
2. Check: 14 rows, years 2012 to 2025; `is_incomplete` is TRUE only for 2025; `year_label` reads `2025*` for 2025; `year_status` text.

### 3.8 `fact_trade_world` (query 7)

1. Recipe P with `fact_trade_world.pq`, name `fact_trade_world`.
2. Check: APPLIED STEPS `SetColumnTypes`, `ZeroWeightToNull`, `MissingStatusWeightToNull`, `AssertEveryRowHasValue`, `AssertGrainIsUnique`.
   Expected 12,967 rows (checked in Part 4; the status bar here may say "999+" because it only profiles 1,000 rows).

### 3.9 `stg_bilateral_all_rows` (query 8, NOT loaded)

1. Recipe P with `stg_bilateral_all_rows.pq`, name `stg_bilateral_all_rows`.
2. In the Queries pane right-click `stg_bilateral_all_rows` > untick **Enable load** (Activer le chargement). The query name turns
   **italic**. That means "used only to feed other queries, not loaded as a table".
3. If a warning says "Disabling load..." or "this query is referenced", click **Continue**/OK.
4. This query holds 14,708 rows and no row filtering. It feeds both `fact_trade_bilateral` and `check_bilateral_totals`.

### 3.10 `fact_trade_bilateral` (query 9)

1. Recipe P with `fact_trade_bilateral.pq`, name `fact_trade_bilateral`.
2. In APPLIED STEPS you see `Source`, `DropWorldPartnerRows`, `DropSelfTradeRows`.
3. Optional row count check: bottom-left status bar, click the profiling text ("Column profiling based on top 1000 rows") and choose
   **Column profiling based on entire data set**. Then click `Source`: 14,708 rows. Click `DropWorldPartnerRows`: 13,386 rows left (1,322 World rows gone).
   Click `DropSelfTradeRows`: 13,368 (18 self-trade rows gone). If the status bar still shows "999+", skip this: Part 4 shows 13,368.
4. Do not edit these steps: they are the graded "remove duplicates" work (Part 11).

### 3.11 `check_bilateral_totals` (query 10)

1. Recipe P with `check_bilateral_totals.pq`, name `check_bilateral_totals`.
2. Check: 509 rows (Part 4), column `is_consistent` TRUE on every row, `abs_difference_usd` at most about 0.01. It reads `stg_bilateral_all_rows`
   and `dim_country`, so both must exist (error "name wasn't recognized" otherwise).

### 3.12 `_Measures` (query 11)

1. Recipe P with `_Measures.pq`, name `_Measures` (underscore first, capital M, plural).
2. Check: a table with one column `placeholder` and one row (value 1). This table is only a home for the DAX measures.

### 3.13 Reference lists (no action, for understanding)

**The 27 EU members used for `is_eu`** (Comtrade codes, each name checked against `dim_country.parquet`; current members, no UK; a static flag, not membership by year):
Austria 40, Belgium 56, Bulgaria 100, Croatia 191, Cyprus 196, Czechia 203, Denmark 208, Estonia 233, Finland 246, France 251,
Germany 276, Greece 300, Hungary 348, Ireland 372, Italy 380, Latvia 428, Lithuania 440, Luxembourg 442, Malta 470, Netherlands 528,
Poland 616, Portugal 620, Romania 642, Slovakia 703, Slovenia 705, Spain 724, Sweden 752.
Easy mistakes the check catches: France is 251 (250 is the ISO number), Italy 380 (not 381), Belgium 56 (58 is the old Belgium-Luxembourg).

**Display labels** (`LabelOverrides` step in `dim_country`): 490 Taiwan (Comtrade's "Other Asia, nes"), 842 United States, 410 South Korea,
643 Russia, 784 UAE, 344 Hong Kong, 275 Palestine, 214 Dominican Republic, 446 Macao, 498 Moldova, 834 Tanzania, 408 North Korea,
418 Laos, 180 DR Congo, 68 Bolivia. Every other country keeps the reference name (the other names among the ~40 largest olive-oil
traders are already short; the list is in `reference/expected.sql` too and must stay identical).

### 3.14 Guard messages and privacy levels

**Guards.** If a refresh fails with "value_usd is null", "duplicate rows" or "not all 27 EU codes": these are deliberate guards, they stop on bad
data instead of loading it. Read the message, check the marts, do not delete the step.

**Formula.Firewall / privacy levels.** If you see `Formula.Firewall: Query 'x' (step 'y') references other queries or steps, so it may
not directly access a data source...` or a yellow bar about privacy levels:
1. In the Power Query Editor: ribbon **File** > **Options and settings** > **Query options** (Options de requête).
2. In the window, under **CURRENT FILE** (not Global), click **Privacy** (Confidentialité).
3. Choose **Ignore the Privacy Levels and potentially improve performance** (Ignorer les niveaux de confidentialité...).
4. Click **OK**. Then **Home** > **Refresh Preview**. All sources are local files, so this is safe here.
(In the main window the same setting is File > Options and settings > Options > Current File > Privacy.)

**File not found.** `DataSource.Error: Could not find file 'C:\...\fact_trade_world.parquet'`:
1. Read the path in the message. Is the folder right? Is there a typo (`olive-oil-value-chain`, `data\marts`)?
2. In the Queries pane click `DataFolder`, and fix the value (Home > Manage Parameters > Manage Parameters, select it, edit **Current Value**). It must end with `\` (it works without, but write it).
3. No quotation marks around the path, no extra space at the end.
4. Open the folder in File Explorer to confirm the file with exactly that name exists (Part 1.1).

**CHECKPOINT 3.** The Queries pane lists 11 entries in this order: `DataFolder`, `dim_country`, `dim_partner`, `dim_commodity`,
`dim_flow`, `dim_year`, `fact_trade_world`, `stg_bilateral_all_rows` (italic), `fact_trade_bilateral`, `check_bilateral_totals`, `_Measures`.
No query shows a red error or a warning triangle. If one does, click it, read the message, and use the "If instead you see" list in 3.1.

---

## Part 4. Close & Apply and check the tables

1. In the Power Query Editor ribbon, **Home** tab, click **Close & Apply** (Fermer et appliquer). Click the main button (top half), not the arrow.
2. The window closes. A dialog "Load" / "Apply query changes" shows tables loading with counts of rows ("12,967 rows loaded"). Wait until it
   disappears. This can take up to a minute or two.
3. If a yellow bar "There are pending changes in your queries that haven't been applied" shows, click **Apply changes**.
4. In the main window, look at the **Data** pane on the right (Report view, top icon on the left edge).
5. Click the **Table view** icon (second icon on the left edge). Click each table in the Data pane and read the bottom-left status bar: "Table: name (N rows)".

**CHECKPOINT 4. The Data pane lists nine tables:**

| Table | Rows |
|---|---|
| `_Measures` | 1 |
| `check_bilateral_totals` | 509 |
| `dim_commodity` | 10 |
| `dim_country` | 269 |
| `dim_flow` | 2 |
| `dim_partner` | 269 |
| `dim_year` | 14 |
| `fact_trade_bilateral` | 13,368 |
| `fact_trade_world` | 12,967 |

Not listed (correct): `DataFolder` (a parameter) and `stg_bilateral_all_rows` (load disabled).

More detail to check in Table view (filters you click here only change the view, not the data):
- `check_bilateral_totals`: column `is_consistent` is TRUE on every row (open the column's filter arrow: only TRUE is listed); `abs_difference_usd` at most about 0.01 (click the column header to sort).
- `dim_country`: the row with `code` 490 (use the `code` column filter arrow and search `490`) shows `display_label` Taiwan and `iso3` TWN. `is_eu` is TRUE on 27 rows (the guard step guarantees it, or the load would have failed).
- `dim_year`: 14 rows; 2025 has `is_incomplete` TRUE.
- `fact_trade_bilateral`: only `year` 2023 (open the `year` filter arrow: only 2023). Also no `partner_code` 0 and no row with `reporter_code` equal to `partner_code`.
- `dim_partner`: the same 269 rows and the same columns as `dim_country`.

**If instead you see:**
- *A table missing from the Data pane:* in Power Query its load is disabled (italic). Right-click it > tick **Enable load** (except `stg_bilateral_all_rows`), Close & Apply again.
- *Different row counts:* `fact_trade_bilateral` shows 14,708 (not 13,368): the drop steps are missing or in a different order; reopen the query in Power Query and compare to the file. `fact_trade_world` is not 12,967: the data was re-pulled; run `uv run python powerbi/reference/run_expected.py` and compare.
- *An error dialog while loading ("Load was cancelled by an error"):* click **Details**, read the first line, then see 3.1 and 3.14.
- *Lines already drawn between tables in the Model view (third icon):* Part 1.3 was missed; Part 5.3 removes them.

Save (**Ctrl+S**) and make a backup copy (Part 10, "Save as" a numbered name such as `olive_oil_trade_v1_after_part4.pbix`).

---

## Part 5. Model: columns, hiding, relationships

### 5.1 Column settings (Table view)

You are in Table view (second icon on the left edge). For each item, click the table in the Data pane, click the column **header**
in the grid, then use the ribbon tab **Column tools** (Outils de colonne), which appears when a column is selected.

1. `dim_year[year_label]`: click table `dim_year`, click header `year_label`, ribbon **Column tools** > **Sort by column** (Trier par colonne) > `year`. (So `2025*` sorts after `2024`.)
2. `dim_commodity[grade_group]`: click table `dim_commodity`, header `grade_group`, **Sort by column** > `grade_group_sort`.
3. `dim_country[iso3]`: table `dim_country`, header `iso3`, **Column tools** > **Data category** (Catégorie de données) > **Country/Region** (Pays/Région).
4. `dim_country[display_label]`: same, header `display_label`, Data category > **Country/Region**.
5. `dim_partner[iso3]`: table `dim_partner`, header `iso3`, Data category > **Country/Region**.
6. **Don't summarize** (Ne pas résumer; French label may differ): for these numeric columns that must never be summed, click the header, then **Column tools** >
   **Summarization** (Synthèse; French label may differ) > **Don't summarize**: `dim_country[code]`, `dim_partner[code]`, `dim_year[year]`,
   and in both fact tables `reporter_code`, `partner_code` (bilateral only), `year`.
7. Check: in the Data pane, `iso3` and `display_label` show a small globe icon; `year_label` has no sigma symbol; `dim_year[year]` has no sigma symbol.

(If the ribbon does not show these buttons, go to **Model view** (third icon), click the column in its table box, and use the
**Properties** pane (Propriétés) on the right: Sort by column, Data category, Summarize by are in its "Advanced" section.)

### 5.2 Hide what nobody should drag into a visual

Go to **Model view** (third icon on the left edge). Tables are boxes with column lists.

How to hide a column: click the column name in its box, then in the **Properties** pane on the right (Propriétés) > **General** switch **Is hidden** (Masqué) to **Yes**.
To hide several at once: click the first column, hold **Shift**, click the last (or hold **Ctrl** and click each), then switch **Is hidden** once. Alternative: right-click the column > **Hide in report view** (Masquer dans la vue Rapport).

Hide:
1. `fact_trade_world`: **all** columns (use measures only).
2. `fact_trade_bilateral`: **all** columns.
3. `dim_country[code]`, `dim_partner[code]`, `dim_commodity[commodity_code]`: hide them (no slicer on this page needs them).
4. **Do not hide** `dim_flow[flow_code]` and `dim_commodity[heading]`: the page filters (Part 7) use those two.
5. `_Measures[placeholder]`: hide. Once the table holds measures (Part 6), it shows a calculator icon: that is the measure table.
6. `check_bilateral_totals`: leave visible (it is the QA table).

Hidden columns are shown greyed in Model view and are absent from the Data pane in Report view. Measures still use them in DAX.

### 5.3 Delete any automatic relationships first

1. In Model view, look at the diagram. If any lines connect the boxes, delete them all:
2. Ribbon **Home** > **Manage relationships** (Gérer les relations). A window lists every relationship.
3. Click a row, click **Delete** (Supprimer), confirm. Repeat until the list is empty. Click **Close** (Fermer).
4. Alternative: click a line in the diagram, press the **Delete** key, confirm with Delete.

**Check:** no line is left in the diagram, and "Manage relationships" is empty.

### 5.4 Create the nine relationships

Each one is **Many to one (\*:1)** from the fact column to the dimension key (the same as one-to-many from the dimension),
**Cross-filter direction: Single** (the dimension filters the fact), **Make this relationship active: ticked**. Nine relationships:

| # | From (many) | To (one) | Cardinality | Direction | Active |
|---|---|---|---|---|---|
| 1 | `fact_trade_world[reporter_code]` | `dim_country[code]` | many to one | single | yes |
| 2 | `fact_trade_world[commodity_code]` | `dim_commodity[commodity_code]` | many to one | single | yes |
| 3 | `fact_trade_world[flow_code]` | `dim_flow[flow_code]` | many to one | single | yes |
| 4 | `fact_trade_world[year]` | `dim_year[year]` | many to one | single | yes |
| 5 | `fact_trade_bilateral[reporter_code]` | `dim_country[code]` | many to one | single | yes |
| 6 | `fact_trade_bilateral[partner_code]` | `dim_partner[code]` | many to one | single | yes |
| 7 | `fact_trade_bilateral[commodity_code]` | `dim_commodity[commodity_code]` | many to one | single | yes |
| 8 | `fact_trade_bilateral[flow_code]` | `dim_flow[flow_code]` | many to one | single | yes |
| 9 | `fact_trade_bilateral[year]` | `dim_year[year]` | many to one | single | yes |

**Recipe R (use it nine times, once per row of the table).** Use the dialog, not drag and drop: it lets you check the settings.

1. Model view, ribbon **Home** > **Manage relationships** (Gérer les relations). The list window opens.
2. Click **New** (Nouvelle relation). A window "Create relationship" opens with two tables, one above the other.
3. In the **first** dropdown (top) choose the fact table from the "From" column of the table (for example `fact_trade_world`). A grid shows its columns and a few rows.
4. Click the **column header** of the "From" column (for example `reporter_code`). The column turns highlighted/grey.
5. In the **second** dropdown (below) choose the dimension table (for example `dim_country`). Click the header of the "To" column (`code`). It is highlighted.
6. Below the grids, check the settings:
   - **Cardinality**: **Many to one (\*:1)**. (Power BI usually sets this by itself.)
   - **Cross-filter direction**: **Single**.
   - **Make this relationship active**: **ticked**.
   - **Assume referential integrity** and **Apply security filter in both directions**: leave **unticked**.
7. Click **Save** (Enregistrer, or **OK**). The window closes and the new relationship appears in the list.
8. Repeat from step 2 (**New**) for the next row of the table. When all nine are done, click **Close**.

Drag and drop also works: in Model view drag the column name from the fact box onto the key column name in the dimension box; but then
open the line (double-click it) and check cardinality, direction and Active as in step 6.

**Nothing** connects `dim_country` and `dim_partner` (they are two separate tables on purpose), and `check_bilateral_totals` and
`_Measures` stay unconnected. If Power BI shows any other relationship line, delete it.

The model is a star with two facts (D15): `dim_country`, `dim_commodity`, `dim_flow`, `dim_year` are shared; `dim_partner` is the
role-playing copy for the destination (D21). `fact_trade_bilateral` has only 2023, so any visual that needs other years uses the
world fact.

**CHECKPOINT 5.**
- **Manage relationships** lists exactly 9 rows, all **Active** ticked. The columns read From: Table (Column), To: Table (Column).
- In the diagram each line has a **\*** at the fact end and a **1** at the dimension end, and an arrow (the filter direction) pointing from the dimension towards the fact.
- Model view shows two stars sharing four dimensions (`dim_country`, `dim_commodity`, `dim_flow`, `dim_year`), `dim_partner` attached to the bilateral fact only. `check_bilateral_totals` and `_Measures` float alone.
- Tip: drag the boxes so the dimensions are on top and the facts below; it only changes the picture.

**If instead you see:**
- *A line with the arrow pointing from the fact to the dimension, or arrows on both ends (Cross-filter direction: Both):* double-click the line, set **Cross-filter direction** to **Single**, and check the "1" end is on the dimension. If the "1" is on the fact, delete the relationship and recreate it (From = fact, To = dimension).
- *Cardinality "Many to many" or "One to one":* the key columns are wrong. Delete and redo, checking you clicked the right column headers (for example `reporter_code`, not `commodity_code`).
- *"Relationship is inactive" (dashed line):* double-click it and tick **Make this relationship active**. There must be only one relationship per pair of tables.
- *Power BI refuses: "can't create a relationship ... ambiguity" or "the column ... contains duplicate values":* you picked a non-key column on the "one" side. The "To" columns are the dimension keys listed above.
- *More than nine lines:* automatic relationships exist (see 5.3). Delete the extras.

Save (Ctrl+S) and make a backup copy.

---

## Part 6. Measures (DAX)

A **measure** is a formula that Power BI recalculates for the year, country, etc. that is selected. All 34 measures live in the
table `_Measures`. The file `measures.dax` has them, with comments; you paste them **one at a time**.

### 6.1 Make sure `_Measures` is ready

1. Go to **Report view** (top icon on the left edge) or Table view. Both have a **Data** pane.
2. In the Data pane, find `_Measures`. Click its name once to select it. (It may have no calculator icon yet; that is normal until the first measure exists.)
3. Open `C:\Users\benje\Iter\olive-oil-value-chain\powerbi\measures.dax` in Notepad or VS Code and keep it open on the side.

### 6.2 How to add ONE measure ("Recipe M")

1. In the Data pane click the table `_Measures` (so the new measure goes into it).
2. Ribbon **Home** (Accueil) > **New measure** (Nouvelle mesure). A **formula bar** appears under the ribbon with the text `Measure =`.
   (If you are in Report view and the button is greyed, click the table in the Data pane first.)
3. Click in the formula bar, press **Ctrl+A** to select the placeholder text, press **Delete**.
4. In `measures.dax` select **one block**: from the measure name (for example `Value USD =`) down to the last line of its formula. Do not include
   the next measure. The `//` comment lines above it are optional (skip them to be safe).
5. Press **Ctrl+C**, go back to Power BI, click in the formula bar, press **Ctrl+V**. The block shows, possibly on several lines.
   The measure name goes **before the `=`** and the formula after it; you paste the whole "Name = formula" text.
6. Press **Enter** (or click the **check mark** at the left of the formula bar). A new line, the measure with a calculator icon, appears under `_Measures` in the Data pane.
7. Tick it off in the list in 6.3.

**If instead you see:**
- *A red squiggly line, or an error banner "The syntax of '...' is incorrect":* you probably pasted only part of the block or two measures together.
  Press **Ctrl+Z**, or select all in the formula bar and delete, and paste exactly one block again. Make sure the last line is included.
  Do not retype it.
- *"A single value for column ... cannot be determined" or "cannot find name '[Value USD]'":* a measure it needs is missing. Create the earlier ones first (order in 6.3).
- *"The column 'x' in table 'y' cannot be found":* a table or column name differs from the queries (spelling or a missing query), or the table is not loaded. Compare Part 4's table list.
- *The measure appears in the wrong table (not under `_Measures`):* click the measure in the Data pane, ribbon **Measure tools** > **Home table** (Table de base; French label may differ) > choose `_Measures`.
- *Typing Enter added a new line instead of confirming:* in the formula bar **Enter** confirms; **Shift+Enter** (or Alt+Enter) makes a new line. If Enter did nothing, click the check mark.
- *The comment lines confuse it:* delete the lines starting with `//` and confirm again.

### 6.3 The 34 measures, in the order to create them

Dependencies come first, so creating them in this order always works. Tick each box as you create it. Names must be exactly these.

**Section 1, base measures**
- [ ] 1. `Value USD`
- [ ] 2. `Weight kg`
- [ ] 3. `Weight kt` (uses `Weight kg`)
- [ ] 4. `Value with weight USD` (uses `Value USD`)
- [ ] 5. `Reporters reporting` (uses `Value USD`)

**Section 2, weight class** (this is the longest one; paste it carefully)
- [ ] 6. `_Class key` (internal; after creating it right-click it in the Data pane > **Hide**)
- [ ] 7. `Weight class` (uses `_Class key`)

**Section 3, coverage**
- [ ] 8. `Value reported USD` (uses `_Class key`, `Value USD`)
- [ ] 9. `Value estimated USD`
- [ ] 10. `Value missing weight USD`
- [ ] 11. `Coverage reported %`
- [ ] 12. `Coverage estimated %`
- [ ] 13. `Coverage missing %`

**Section 4, unit value and implied volume**
- [ ] 14. `World unit value` (uses `_Class key`, `Value with weight USD`, `Weight kg`)
- [ ] 15. `World unit value (complete years)`
- [ ] 16. `World unit value (incomplete year)`
- [ ] 17. `Implied volume kg` (uses `World unit value`)
- [ ] 18. `Implied volume kt`
- [ ] 19. `Column colour (grey if year incomplete)`

**Section 5, growth and average**
- [ ] 20. `Value YoY % (like-for-like)`
- [ ] 21. `Value YoY % (all reporters)`
- [ ] 22. `Reporters in both years`
- [ ] 23. `Value 3y avg`

**Section 6, shares and ranks**
- [ ] 24. `Share of world exports`
- [ ] 25. `Top 10 exporters share`
- [ ] 26. `Exporter rank`
- [ ] 27. `Incomplete year footnote` (uses `Reporters reporting`)

**Section 7, bilateral fact**
- [ ] 28. `Bilateral value USD`
- [ ] 29. `Bilateral weight kg`
- [ ] 30. `Bilateral flow rank` (uses `Bilateral value USD`)
- [ ] 31. `Bilateral vs world total` (uses `Bilateral value USD`, `Value USD`)

**Section 8, QA table**
- [ ] 32. `QA rows checked`
- [ ] 33. `QA rows out of tolerance`
- [ ] 34. `QA max abs difference USD`

Names with brackets, percent signs and parentheses (for example `Value YoY % (like-for-like)`) are valid names. In formulas, a measure is written with square brackets, e.g. `[Value USD]`.

### 6.4 Formats and display folders

**Format** (the way the number is shown). Click the measure in the Data pane, then ribbon **Measure tools** (Outils de mesure) >
**Format** dropdown (and the **Decimal places** box next to it):

| Measures | Format | Decimals |
|---|---|---|
| `Value USD`, `Value with weight USD`, `Value reported USD`, `Value estimated USD`, `Value missing weight USD`, `Value 3y avg`, `Bilateral value USD` | Currency ($) or Whole number, with the **thousands separator** (the `,` button) | 0 |
| `Weight kg`, `Weight kt`, `Implied volume kg`, `Implied volume kt`, `Bilateral weight kg` | Whole number, thousands separator | 0 |
| `Coverage reported %`, `Coverage estimated %`, `Coverage missing %`, `Value YoY % (like-for-like)`, `Value YoY % (all reporters)`, `Share of world exports`, `Top 10 exporters share`, `Bilateral vs world total` | Percentage | 1 |
| `World unit value`, `World unit value (complete years)`, `World unit value (incomplete year)` | Decimal number | 2 |
| `Reporters reporting`, `Reporters in both years`, `Exporter rank`, `Bilateral flow rank`, `QA rows checked`, `QA rows out of tolerance` | Whole number | 0 |
| `QA max abs difference USD` | Decimal number | 3 |
| `Weight class`, `Incomplete year footnote`, `Column colour (grey if year incomplete)`, `_Class key` | none (text) | |

For value measures the display units (Millions or Billions) are set on each visual (Part 8), not here.

**Display folder** (optional but tidy: groups the measures in the Data pane):
1. Go to **Model view** (third icon).
2. In the Data pane (or inside the `_Measures` box) click the first measure of a group, then **Ctrl+click** the others of that group.
3. In the **Properties** pane on the right > **General** > **Display folder** (Dossier d'affichage; French label may differ), type the folder name and press **Enter**.
4. Folders to use: `1 Base` (measures 1-5), `2 Weight class` (6-7), `3 Coverage` (8-13), `4 Unit value` (14-19), `5 Growth` (20-23), `6 Shares` (24-27), `7 Bilateral` (28-31), `8 QA` (32-34).

### 6.5 Quick test before drawing anything

1. Go to **Report view** (top icon on the left edge).
2. In the Visualizations pane (the grid of icons), click the **Card** icon (a rectangle with "123"; hover to read "Card").
   A blank card appears on the canvas.
3. In the Data pane expand `_Measures` (click the arrow beside it), and drag `Value USD` onto the card's **Fields** well (or tick its checkbox).
4. With no filter at all the card shows about **262,010,876,535** (262.0 billion), the sum of both flows, both headings and all years. That is fine, the page filters come next.
5. Delete this test card: click it, press **Delete**.

**CHECKPOINT 6.**
- `_Measures` shows the calculator icon and lists 34 items (33 visible plus the hidden `_Class key`; hidden items show only when you tick "View hidden" in the Data pane menu).
- The test card showed about 262.0 billion. If it shows nothing, a number with many zeros, or a very different number, check: `Value USD`'s formula must read `SUM ( fact_trade_world[value_usd] )`.
- Not one measure shows an error icon (a red triangle). If one does, click it and read the message, then use Recipe M's "If instead you see".
- Save (Ctrl+S) and make a backup copy.

---

## Part 7. Page 1: set up the page and the page filters

### 7.1 Name the page and set the size

1. Report view. At the very bottom, double-click the tab **Page 1** (Page 1). Type `1 Global picture`. Press Enter.
2. Click an empty spot of the canvas (so nothing is selected).
3. In the Visualizations pane click the **Format page** icon (the paintbrush over a page icon, Mettre en forme la page).
4. Expand **Canvas settings** (Paramètres du canevas; French label may differ). Set **Type** to **16:9**. (It is usually 16:9 already: 1280 x 720 pixels.)
5. Ribbon **View** (Affichage) > **Page view** (Affichage de la page) > **Fit to page** (Ajuster à la page).
6. Colours used on the page: olive `#4C6B3A`, gold `#C9A227`, brown `#8C4A2F`, grey for incomplete `#BDBDBD`, text `#333333`. Font Segoe UI.
   How to set a custom colour on any visual: click the colour square > **More colors...** (Plus de couleurs...) > **Custom** tab > type the hex code (without `#` if the box already has it) > OK.
   You can also set the font under Format visual > General or the text box's font box (Segoe UI is the default of Power BI).

### 7.2 Page filters (do this first)

Page filters apply to every visual on the page, so you set them before drawing.

1. If the **Filters** pane is not visible: ribbon **View** > tick **Filters**.
2. In the **Data** pane expand `dim_commodity`. Drag the field `heading` into the Filters pane, into the box labelled
   **Add data fields here** under **Filters on this page** (Filtres sur cette page). (Not under "on all pages", not under "on this visual".)
3. The card `heading` opens. **Filter type** must be **Basic filtering** (Filtrage de base). Tick **1509** only (olive oil; D12, D20). The "1509R not split by grade" line is included because it belongs to heading 1509.
4. In the Data pane expand `dim_flow`. Drag `flow_code` into the same **Filters on this page** area.
5. Basic filtering, tick **X** only (exports, FOB; D20).

Every visual below is now limited to these two filters.

**CHECKPOINT 7.**
- The page tab reads `1 Global picture`. The Filters pane, under "Filters on this page", shows `heading is 1509` and `flow_code is X`.
- Quick test: draw a Card with `Value USD`: it must show about **121.1 billion** (all years, exports, heading 1509; 121,081.6 M). Then delete the card.
- If it shows 262.0 billion, the page filters are missing or set on the visual instead of the page. If it shows other values, you ticked more than one value.

---

## Part 8. Page 1: the visuals

### 8.0 Recipes used below, and the layout

**Layout.** Positions are x, y, width, height in pixels at 1280 x 720.

| # | Visual | Position | Content |
|---|---|---|---|
| T | Text box | 24, 10, 860 x 44 | Title: **Global olive oil trade: how much, and at what price** (20 pt bold). Subtitle line (11 pt grey): *HS 1509 olive oil, exports (FOB), nominal USD. Source: UN Comtrade.* |
| S | Slicer | 24, 58, 1232 x 38 | year |
| C1 | Card | 24, 104, 300 x 88 | world export value |
| C2 | Card | 332, 104, 300 x 88 | growth |
| C3 | Card | 640, 104, 300 x 88 | unit value |
| C4 | Multi-row card | 948, 104, 308 x 88 | coverage |
| V1 | Line and clustered column | 24, 200, 620 x 250 | value and implied volume |
| V2 | Line chart | 652, 200, 604 x 250 | unit value |
| V3 | Clustered bar | 24, 458, 300 x 226 | top 10 exporters |
| V4 | Filled map | 332, 458, 400 x 226 | map 2023 |
| V5 | Table | 740, 458, 516 x 226 | top 20 flows |
| Q | Card | 900, 10, 356 x 44 | bilateral total check |
| F | Card | 24, 688, 1232 x 28 | footnote |

**Recipe A, add a visual.**
1. Click an empty spot of the canvas (nothing selected).
2. In the **Visualizations** pane, in the grid of icons, click the icon named in the step. Hover over an icon to read its name. A grey empty visual appears on the canvas and the **Build visual** tab (bar-chart icon) lists its **wells** (X-axis, Values...).
   Icon guide: **Card** = a rectangle with "123"; **Multi-row card** = a rectangle with several small lines stacked; **Slicer** = a small square with a funnel; **Line chart** = a zigzag line on axes; **Line and clustered column chart** = bars with a line over them; **Clustered bar chart** = horizontal bars side by side; **Table** = a small grid; **Filled map** = a map with some countries shaded; **Treemap** = nested coloured rectangles.

**Recipe B, put a field in a well.**
1. In the **Data** pane, click the small arrow beside the table name to expand it.
2. Drag the field name (a column, or a measure with a calculator icon) onto the **well** named in the step, in the Build visual tab. The field name appears inside the well.
3. Do not tick checkboxes in the Data pane: Power BI would put the field in a well of its own choice.
4. To remove a wrong field: in the well, click the small **X** or click the field's arrow > **Remove field**.

**Recipe C, rename a field in a well (display name for this visual only).** In the well, double-click the field name (or click its arrow > **Rename for this visual**), type the new name, press **Enter**.

**Recipe D, position and size.** Select the visual > **Format visual** tab (paintbrush) > **General** sub-tab > **Properties** (Propriétés) >
**Size** (Height, Width) and **Position** (Horizontal, Vertical) boxes: type the numbers and press Enter. (Horizontal = x, Vertical = y.)

**Recipe E, title and subtitle.** Select the visual > **Format visual** > **General** sub-tab > **Title** > switch **On** > in **Text** type the title. For a subtitle: **Subtitle** inside the same area, switch **On**, type it. (In older releases, Title is in the same list as the other cards and the card is called "Title".)
If you cannot find a setting, use the **Search** box at the top of the Format pane and type its name.

**Recipe F, switch the slicer off for this visual ("Edit interactions").** Used for V1, V2, V4, V5 and Q, **right after you create each one**.
1. Click the **year slicer S** (build it first, 8.2).
2. Ribbon tab **Format** (Format) > **Edit interactions** (Modifier les interactions). Little icons appear at the top-right of every other visual.
3. On the visual you just created, click the **none** icon (a circle with a slash, "None", Aucun).
4. Click **Edit interactions** again in the ribbon to leave the mode.
(C1, C2, C3, C4 and V3 keep the default: the slicer filters them.)

**Recipe G, visual-level filter.** The **Filters** pane shows the selected visual's filters under **Filters on this visual**. Drag a field from the Data pane into **Add data fields here** there.

**Recipe H, format number display.** For a card: select it > **Format visual** > **Visual** sub-tab > **Callout value** (in a card this is where the big number's look is set; in an older card it is called "Data label") > **Display units** (Unités d'affichage) and **Value decimal places** (Décimales de valeur).

### 8.1 T. Title text box

1. Ribbon **Insert** (Insérer) > **Text box** (Zone de texte). A text box appears.
2. Click inside it, type the title: `Global olive oil trade: how much, and at what price`.
3. Select the text (Ctrl+A) and use the small toolbar above the box: font **Segoe UI**, size **20**, **Bold**, colour `#333333`.
4. Press **Enter** to start a new line and type: `HS 1509 olive oil, exports (FOB), nominal USD. Source: UN Comtrade.` Select that line: size **11**, not bold, colour grey.
5. Recipe D: position 24, 10, size 860 x 44.

(Optional: if the two lines do not fit in 44 pixels height, reduce the title font to 18.)

**CHECKPOINT 8.1.** The title and the grey subtitle sit at the top left.

### 8.2 S. Year slicer

1. Recipe A, icon **Slicer**.
2. Recipe B: drag `dim_year[year_label]` (table `dim_year`, field `year_label`) into the **Field** well.
3. **Format visual** > **Visual** sub-tab > **Slicer settings** (Paramètres du segment; French label may differ) > **Options** > **Style** > **Tile** (or "Tile/Horizontal").
4. In **Slicer settings** > **Selection** switch **Single select** (Sélection unique) **On**, and **Select all** option **Off**.
5. Recipe D: position 24, 58, size 1232 x 38.
6. Click the tile **2023**. Keep it selected when you save (or 2024).

**CHECKPOINT 8.2.** A row of 14 year tiles from 2012 to `2025*`, in this order (the `Sort by column` from 5.1), with 2023 highlighted.
- *Tiles in a strange order or `2025*` first:* redo 5.1 step 1 (sort `year_label` by `year`).
- *A vertical list instead of tiles:* redo step 3.
- *The slicer lets you select several years or "Select all":* redo step 4.

### 8.3 C1. World export value

1. Recipe A, icon **Card**.
2. Recipe B: drag `_Measures[Value USD]` into the **Fields** well.
3. Recipe E: title `World exports, selected year`.
4. Recipe H: **Display units** = **Billions** (Milliards), **Value decimal places** = **1**.
5. Recipe D: position 24, 104, size 300 x 88.

**CHECKPOINT 8.3.** With 2023 selected the card shows **11.9bn** (11,875.5 M); with 2024, 15.3bn.
- *Shows 121.1bn (or 262.0bn):* the slicer does not filter this card. Click the card and check; Edit interactions must not have set "none" on C1.
- *Shows one huge number whatever you click:* the slicer's field is not `dim_year[year_label]` or a relationship (4, `fact_trade_world[year]` to `dim_year[year]`) is missing: check Part 5.

### 8.4 C2. Growth like-for-like

1. Recipe A, **Card**.
2. Recipe B: `_Measures[Value YoY % (like-for-like)]` into the **Fields** well.
3. Recipe B: into the **Tooltips** well (further down in Build visual) drag `_Measures[Value YoY % (all reporters)]` and `_Measures[Reporters in both years]`.
4. Recipe E: title `Growth vs previous year (reporters present in both years)`.
5. Check that the number shows as a percentage with 1 decimal (it inherits the measure's format; if not, Measure tools > Format > Percentage, 1 decimal).
6. Recipe D: position 332, 104, size 300 x 88.

**CHECKPOINT 8.4.** With 2023: **+22.0%** (hover: all reporters +22.3%, 107 reporters in both years). 2024: +29.6%. 2025: -19.2% (plain -28.0%).
- *Blank:* more than one year is in the filter, or the slicer is cleared. Click a year.

### 8.5 C3. World unit value

1. Recipe A, **Card**.
2. Recipe B: `_Measures[World unit value]` into **Fields**.
3. Recipe E: title `World unit value, USD per kg`; subtitle `Only reporters with usable weight (see coverage)`.
4. Format: 2 decimals (Callout value > Value decimal places 2, or the measure format).
5. Recipe D: position 640, 104, size 300 x 88.

**CHECKPOINT 8.5.** 2023: **6.51**. 2024: **8.52**.
- *Blank everywhere:* a relationship is missing so `_Class key` sees no lines (check relationship 2, `dim_commodity`; Part 9 list).

### 8.6 C4. Coverage card (D19)

1. Recipe A, icon **Multi-row card**.
2. Recipe B: drag into the **Fields** well, in this order: `[Coverage reported %]`, `[Coverage estimated %]`, `[Coverage missing %]` (from `_Measures`).
3. Recipe C: rename them in the well: `Weight reported`, `Weight estimated`, `Weight missing`.
4. Recipe E: title `Share of export value by weight class, selected year`.
5. Format as percentage, 1 decimal.
6. Recipe D: position 948, 104, size 308 x 88.

**CHECKPOINT 8.6.** 2023: **66.2% / 21.8% / 12.0%**. The three always add to 100%.
- *Only one field shows:* the other two are not in the well; add them.

### 8.7 V1. World exports, value and implied volume 2012-2025

1. Recipe A, icon **Line and clustered column chart**.
2. Recipe B: `dim_year[year_label]` into **X-axis**.
3. Recipe B: `[Value USD]` into **Column y-axis**.
4. Recipe B: `[Implied volume kt]` into **Line y-axis**.
5. Recipe B: into **Tooltips**: `[Coverage missing %]` and `[Weight kg]`. Recipe C: rename `Weight kg` to `Plain sum of reported weights, kg`. (So the viewer sees how much value has no weight that year and how far the plain sum is from the estimate.)
6. Recipe F: slicer interactions **none** for V1.
7. Colours of columns: **Format visual** > **Visual** > **Columns** > **Colors** (Couleurs) > click **fx** (the small "fx" button beside the colour) > in the window **Format style** = **Field value** > **What field should we base this on?** = `Column colour (grey if year incomplete)` > **OK**. (This gives 2025 grey.)
8. Line: **Visual** > **Lines** > **Color** gold `#C9A227`. **Markers** > switch **On**.
9. Axes: **Visual** > **Y axis** > there are two entries (column axis on the left, line axis on the right, "secondary"): for the column one set **Title** On, text `USD`, and **Display units** = **Billions**; for the secondary (line) one set **Title** On, text `implied volume (estimate), thousand tonnes`. (If you cannot find them, use the Format pane **Search** box with "Y axis".)
10. Recipe E: title `World exports: value (columns) and implied volume, estimate (line)`; subtitle `Implied volume = world export value / world unit value; an estimate`.
11. Caption under the chart (the line is an estimate, not the plain sum of weights): it is the whole world export value divided by the world unit value,
    which is built only from reporters with usable weight (D19), so it does not dip when a big exporter has no weight. Caption text:
    `Implied volume = world export value / world unit value (reporters with usable weight). An estimate.` Put it as extra text of the subtitle (you did), or,
    if you want it as a separate caption: add a **Text box** (Insert > Text box), size 9 pt grey, place it at the bottom edge of V1 and reduce V1's Height to about 232 so they do not overlap.
12. Recipe D: position 24, 200, size 620 x 250.

**CHECKPOINT 8.7.** 14 columns 2012 to `2025*`, the 2025 column is **grey** and the rest are olive; a gold line on a second axis.
- Hover over 2015: value 7,311 M (7.3bn), implied volume **1,819.7** kt. Hover over 2023: 11,875.5 M, 1,824.5 kt, tooltip Coverage missing 12.0% and plain weight 1,684.5 kt.
- *All columns the same colour:* the fx step failed; redo step 7 and pick the field-value option.
- *The columns show a total of all years in one bar, or the same value in every column:* `dim_year[year_label]` is not in X-axis, or relationship 4 is missing; check Part 5.
- *The slicer still filters V1 (only one column):* redo Recipe F.

### 8.8 V2. World unit value 2012-2025

1. Recipe A, icon **Line chart**.
2. Recipe B: `dim_year[year_label]` into **X-axis**.
3. Recipe B: into **Y-axis** (in some releases the well is called **Values**): `[World unit value (complete years)]`, then `[World unit value (incomplete year)]`.
4. Recipe B: into **Tooltips**: `[Coverage reported %]`, `[Coverage estimated %]`, `[Coverage missing %]`.
5. Recipe F: slicer interactions **none** for V2.
6. **Format visual** > **Visual** > **Lines**: in the **Series** dropdown choose `World unit value (complete years)`: colour olive `#4C6B3A`, **Line width** 2.5.
7. **Visual** > **Markers**: series `World unit value (complete years)`: **On**.
8. In **Lines**, choose series `World unit value (incomplete year)`: **Line width** 0 (or transparency 100%). In **Markers** choose the same series: **Size** 9, colour grey `#BDBDBD`.
9. Recipe E: title `World unit value, USD per kg (reporters with usable weight)`.
10. Recipe D: position 652, 200, size 604 x 250.

**CHECKPOINT 8.8.** An olive line with markers from 2012 to 2024, and a lone grey marker at `2025*`. Hover 2023: **6.51**; 2024: **8.52**; 2015: 4.02; 2025: **6.28**.
- *No line, only dots:* the complete-years measure is on its own series with no neighbouring points: check you did not put a hidden filter; or the chart type is scatter.
- *The grey line joins 2024 and 2025:* line width of the incomplete series is not 0.

### 8.9 V3. Top 10 exporters

1. Recipe A, icon **Clustered bar chart** (horizontal bars).
2. Recipe B: `dim_country[display_label]` into **Y-axis**.
3. Recipe B: `[Share of world exports]` into **X-axis**.
4. In the **Filters** pane, under **Filters on this visual**, find `display_label` (it was added when you dropped it in the well). Click it to expand:
   **Filter type** = **Top N** (N premiers) > **Show items** = **Top** and `10` > **By value**: drag `[Value USD]` from the Data pane into the **By value** box > click **Apply filter** (Appliquer le filtre).
5. Sort: click the visual, then the `...` (More options) at its top-right corner > **Sort axis** > `Share of world exports`, then `...` > **Sort descending**.
6. **Format visual** > **Visual** > **Data labels** (Étiquettes de données) > **On**; percentage with 1 decimal (it inherits the measure's format).
7. Recipe E: title `Top 10 exporters, share of world exports (selected year)`.
8. Add the number `[Top 10 exporters share]` (96.4% in 2023): the top 10 hold about 96% every year, so the ranking, not the total, is the information. A subtitle cannot hold a measure value, so use one of these:
   - easiest: drag `[Top 10 exporters share]` into V3's **Tooltips** well;
   - or a small card: Recipe A, **Card**, field `[Top 10 exporters share]`, title off, place it over the top-right corner of V3 (for example position 214, 462, size 106 x 34), then Recipe F is **not** needed (the slicer should filter it like V3).
9. Recipe D: position 24, 458, size 300 x 226.

**CHECKPOINT 8.9.** For 2023: Spain 36.6%, Italy 18.6%, Greece 10.6%, Tunisia 10.2%, Portugal 9.9%, Turkiye 6.2%, Argentina 1.8%,
Chile 1.0%, France 1.0%, United States 0.5%. Top 10 combined: **96.4%**. (The data spells it "Türkiye".)
- *More than 10 bars or other countries:* the Top N filter was not applied (click **Apply filter**).
- *All bars show 100% or the shares do not add up:* a relationship is missing (`fact_trade_world[reporter_code]` to `dim_country[code]`).
- *One big total instead of one bar per country:* `display_label` is in the wrong well (it must be in Y-axis), or relationship 1 is missing.

### 8.10 V4. Map

1. Recipe A, icon **Filled map**.
2. Recipe B: `dim_country[iso3]` into **Location**.
3. Recipe B: `[Value USD]` into **Color saturation** (Saturation des couleurs; French label may differ). (In some releases this well is called **Color saturation** under Location.)
4. Recipe B: into **Tooltips**: `dim_country[display_label]` and `[Share of world exports]`.
5. Recipe F: slicer interactions **none** for V4.
6. Recipe G: visual filter: drag `dim_year[year]` into **Filters on this visual**, Basic filtering, tick **2023** only.
7. Colours: **Format visual** > **Visual** > **Fill colors** (or **Colors**; French label may differ) > the **fx** button > **Format style** = **Gradient** > based on `Value USD` > **Minimum** colour white, **Maximum** colour olive `#4C6B3A` > OK.
8. Recipe E: title `Export value by country, 2023`.
9. Recipe D: position 332, 458, size 400 x 226.

**CHECKPOINT 8.10.** A world map where Spain is the darkest, then Italy, Greece, Tunisia, Portugal; hover over Spain: 36.6%.
- If a country does not colour (Taiwan, Turkiye), put `dim_country[display_label]` in **Location** instead of `iso3`.
- **If the map visual is disabled** (a greyed icon, or the message "Map and Filled Map visuals are disabled" / "can't display"):
  1. File > **Options and settings** > **Options** > **Security** (Sécurité) > tick **Use Map and Filled Map visuals** > OK, restart Power BI, reopen the file.
  2. If it is still disabled (blocked by the organisation, or it still shows "can't display"): do not try to unblock it. Replace V4 by a **Treemap**
     (nested rectangles icon): **Category** = `dim_country[display_label]`, **Values** = `[Value USD]`, same 2023 visual filter (step 6), plus a visual
     filter on `display_label`: **Top N**, 15, **By value** `[Value USD]`, Apply. Keep V5 as the page carrier. D20 requires the top-20 flows visual for this reason. No custom visuals.
- *The whole map is one colour:* the field is in the wrong well; `[Value USD]` must be in **Color saturation**, not in Tooltips.

### 8.11 V5. Top 20 flows

1. Recipe A, icon **Table**.
2. Recipe B: into **Columns** (the well is also called **Values**) add, in this order: `dim_country[display_label]`, `dim_partner[display_label]`, `[Bilateral value USD]`.
3. Recipe C: rename them `Exporter`, `Destination`, `Value 2023`.
4. Recipe F: slicer interactions **none** for V5.
5. In the **Filters** pane, under **Filters on this visual**, drag the **measure** `[Bilateral flow rank]` from the Data pane into **Add data fields here**.
6. Click the new filter card: **Filter type** = **Advanced filtering** (Filtrage avancé) > the first dropdown **is less than or equal to** > type `20` > click **Apply filter**.
7. Sort: click the column header **Value 2023** until the small arrow points down (descending).
8. **Format visual** > **Visual** > **Cell elements** (Éléments de cellule) > in **Series** choose `Value 2023` > **Data bars** > **On**.
9. **Visual** > **Totals** > **Off** (the row "Total" must disappear).
10. Recipe E: title `Top 20 export flows, 2023 (as reported by the exporter; World and self-trade rows removed)`.
11. Recipe D: position 740, 458, size 516 x 226.

**CHECKPOINT 8.11.** About 20 rows. Top rows: Spain > Italy **969.8M**, Greece > Italy 822.4M, Italy > United States 719.8M, Spain > United States 683.2M, Portugal > Spain 570.5M ... The 20 flows together are 7,772.8M = 65.5% of all bilateral exports.
If the table shows more than 20 rows there is a tie at rank 20: acceptable.
- *The value column shows a huge or equal number on every row:* `Bilateral value USD` is fine but a relationship is missing (5 or 6, or no dim_partner). Check Part 5.
- *Value is shown in dollars, not millions:* set **Display units** to Millions in the column's Format settings (Cell elements > Values > Display units), optional.
- *Every row shows the same exporter or an empty Destination:* relationship 6 (`partner_code` to `dim_partner[code]`) is missing or inactive.
- *All rows, hundreds of them:* the rank filter was not applied (step 6, click **Apply filter**).

### 8.12 Q. Bilateral total check

1. Recipe A, **Card**. Recipe B: `[Bilateral vs world total]` into **Fields**.
2. Recipe F: slicer interactions **none** for Q.
3. Recipe E: title `Check: bilateral total vs world total, 2023`.
4. Recipe D: position 900, 10, size 356 x 44.

**CHECKPOINT 8.12.** Expected **100.0%**.
- *About 200%:* the Power Query step `DropWorldPartnerRows` is missing or wrong (D15, D17). Reopen `fact_trade_bilateral` in Power Query and check Part 3.10.
- *Blank:* page filters missing or relationship 8/7 (`dim_flow`, `dim_commodity` for the bilateral fact) missing.

### 8.13 F. Footnote

1. Recipe A, **Card**. Recipe B: `[Incomplete year footnote]` into **Fields**.
2. **Format visual** > **Visual** > **Category label** (Étiquette de catégorie) > **Off**.
3. **Visual** > **Callout value**: font size **10**, colour grey.
4. Recipe D: position 24, 688, size 1232 x 28.

**CHECKPOINT 8.13.** It reads: "* 2025 is incomplete: 98 reporters so far against 116 in 2024. Greyed out. Growth into 2025 compares only reporters present in both years."
- *Text cut off:* widen the card or reduce the font; text wraps off in a card, so make it 1232 wide.

### 8.14 The incomplete year (2025), checklist

- [ ] V1 column for 2025 is grey (field-value colour rule).
- [ ] V2 point for 2025 is a lone grey marker.
- [ ] The axis label reads `2025*`.
- [ ] Footnote F is on the page.
- [ ] C2 shows the like-for-like growth (not the plain one) when 2025 is selected.

Save (Ctrl+S) and make a backup copy.

---

## Part 9. Verify against the expected values

Open `expected_values.md` next to Power BI. For each, pick the year in slicer S and read the card; hover over chart points.

| Check | 2015 | 2023 | 2024 | 2025 |
|---|---|---|---|---|
| World export value (C1), M USD | 7,311.3 | 11,875.5 | 15,294.9 | 11,012.7 |
| Implied volume, kt (V1 line, `[Implied volume kt]`) | 1,819.7 | 1,824.5 | 1,795.6 | 1,754.5 |
| Plain weight sum, kt (V1 tooltip, `[Weight kg]` / 1e6) | 1,819.6 | 1,684.5 | 1,780.0 | 1,925.0 |
| World unit value (C3), USD/kg | 4.02 | 6.51 | 8.52 | 6.28 |
| Coverage reported / estimated / missing (C4) | 91.4 / 8.6 / 0.0 | 66.2 / 21.8 / 12.0 | 76.5 / 22.1 / 1.4 | 39.2 / 12.6 / 48.3 |
| YoY like-for-like (C2) | +4.0% | +22.0% | +29.6% | -19.2% |
| YoY plain, in the C2 tooltip | +4.0% | +22.3% | +28.8% | -28.0% |

Also: Top 10 share 2023 96.4% (V3); Q = 100.0%; V5 first row Spain > Italy 969.8M; `check_bilateral_totals` table (QA rows
out of tolerance = 0, 509 rows checked, max difference about 0.01 USD). To see the QA numbers, add a temporary Card for each of
`[QA rows checked]`, `[QA rows out of tolerance]`, `[QA max abs difference USD]` (then delete them), or look at the table in Table view.

Single-country test: click Tunisia in V3. V2 shows a unit value in every year except 2023 and 2025 (2023 class missing because only 36% of
its value has weight; 2025 no data) and 2024 is shown because its weights are estimated (class estimated, 9.98 USD/kg). C4 for
Tunisia 2023 shows 100% missing. Click Spain: unit value blank in 2012, 2014, 2019, 2025. (Click the bar again to clear the selection.)

Optional diagnostic visual (delete before submitting): a *Matrix* (Matrice; a grid with row and column headings), rows `dim_country[display_label]` (Top N 10), columns
`dim_year[year]`, values `[Weight class]`. Compare with the class table in `expected_values.md` ("D9 class of the five chart reporters").

If a number is off:
- Everything is 2x: partner = World drop missing (Q shows 200%).
- Cards show the sum of two flows: page filter flow = X is missing.
- Unit value blank everywhere: a relationship is missing, so `_Class key` sees no lines (check relationship 2, `dim_commodity`).
- Unit value correct for one year, blank in the total: expected, `[World unit value]` works with any year context, check the card has a year.
- `Value YoY %` blank: more than one year is in the context (no year slicer selection).
- A visual shows **one big total** (one bar, or the same number in every row): the field is in the wrong well, or the relationship from the fact to that dimension is missing or inactive. Compare the field's table and the relationship list in Part 5.

---

## Part 10. Save and submit

### 10.1 Save often

1. Save with **Ctrl+S** after every part, and any time you finish a visual.
2. At the end of each part also do **File** > **Save as** (Enregistrer sous) and give a numbered name: `olive_oil_trade_v1_after_part4.pbix`, `..._after_part6.pbix`, `..._after_part8.pbix`. Then continue working in the new file (the title bar shows which file you are in). If something breaks, open the last good copy.
3. Where: `C:\Users\benje\Iter\olive-oil-value-chain\powerbi\` is fine: the `.pbix` is ignored by git (`*.pbix` in `.gitignore`). If you prefer to keep it outside the repo,
   any folder works: only `DataFolder` must still point to the marts when you refresh.
4. The final file name to submit: `olive_oil_trade_v1.pbix`.

### 10.2 If Power BI crashes or freezes

1. Wait one minute: a heavy refresh (Close & Apply, a new visual) can look frozen.
2. If it is really closed: start Power BI Desktop again. A window "Recover files" (Récupérer des fichiers) usually lists your unsaved file: click it, then **Save as** immediately.
3. If no recovery appears, open the last saved copy (File > Open report > Browse reports). The recovery files are kept in `C:\Users\benje\AppData\Local\Microsoft\Power BI Desktop\AutoRecovery`.
4. If it crashes whenever you do one action, note which step number and what error you saw (Part 12) and try the step again after a restart.

### 10.3 Submit

- For submission, copy the `.pbix` and the five Parquet files (the "datasets used") together. The `.pbix` already contains the data, so
  it opens without them; they are only needed to refresh.
- Before sending: ribbon **Home** > **Transform data** drop-down arrow > **Edit parameters** (Modifier les paramètres) shows the path. It does not matter on the examiner's machine unless they refresh.

### 10.4 "Ready to submit" checklist

- [ ] The Data pane lists nine tables with the row counts of Checkpoint 4.
- [ ] The Model view shows nine relationships, no extra line, `dim_partner` linked only to the bilateral fact.
- [ ] All 34 measures exist, none shows an error, `_Class key` is hidden.
- [ ] Page filters `heading = 1509` and `flow_code = X` are on the page.
- [ ] Year slicer selected on 2023 (or 2024) and saved that way.
- [ ] C1 11.9bn, C2 +22.0%, C3 6.51, C4 66.2% / 21.8% / 12.0% (2023).
- [ ] V1 shows 14 columns, grey 2025, gold line; V2 shows the lone grey 2025 marker; V3 top 10 with Spain 36.6%; V4 map (or treemap fallback); V5 top 20 flows with Spain > Italy 969.8M.
- [ ] Q shows 100.0%. Footnote F is present.
- [ ] Part 9 table: every number matches.
- [ ] The diagnostic Matrix and temporary cards are deleted.
- [ ] Power Query steps are untouched (Part 11 list).
- [ ] File saved as `olive_oil_trade_v1.pbix`; `git status` does not list it.

---

## Part 11. What is graded here and what to say (brief 7.1, 7.2, 7.3, 7.6)

**Power Query (brief 7.1 and 7.6): the work is in these steps. Be ready to point at each.**

| Brief item | Where | Steps to show |
|---|---|---|
| Remove duplicates | `fact_trade_bilateral` | `DropWorldPartnerRows`: the partner = World rows are the sum of the partner rows, so keeping them doubles every total. `check_bilateral_totals` proves it first (509 reporter-flow-headings, difference below 0.01 USD). Then `DropSelfTradeRows` (18 rows, D18). Be exact: this is a structural duplicate removal. The `AssertGrainIsUnique` steps are guards (dbt already guarantees unique rows), they stop the refresh instead of removing anything. |
| Handle missing values | `fact_trade_world`, `stg_bilateral_all_rows`, `dim_commodity` | `ZeroWeightToNull`, `MissingStatusWeightToNull` (weight stays null, never 0, D9), `AssertEveryRowHasValue`, `NullVintagesToLabel`, `EmptyIso3ToNull`. Be exact: on today's data the two weight steps change nothing, dbt already delivers null; they are the safety net. |
| Custom columns | `dim_country`, `dim_year`, `dim_flow`, `dim_commodity`, `check_bilateral_totals` | `display_label`, `is_eu`, `is_incomplete`, `year_label`, `valuation_basis`, `commodity_label`, `grade_group_sort`, `difference_usd`, `is_consistent`. |
| Mapping tables / display labels | `dim_country` | `LabelOverrides` (Taiwan for code 490 and 14 shortened names), `MergeLabelOverrides`, `AddDisplayLabel` with fallback to the reference name. Region grouping is deferred to M4 (D21). |
| Date table | `dim_year` | List of years built in M, `is_incomplete`. |
| Merge / reference | `dim_partner`, `check_bilateral_totals`, `dim_country` | Reference query for the role-playing dimension; nested join of reporter names. |
| Parameter / refresh | `DataFolder` | One parameter drives the Parquet reads (five `Parquet.Document` calls: `dim_country`, `dim_commodity`, `dim_flow`, `fact_trade_world`, `stg_bilateral_all_rows`). |
| Layer boundary (D17) | all | dbt: keys, raw measures, weight status, remainder line, tests. Power Query: labels, flags, year table, World and self-trade drops. DAX: ratios and growth. |

**DAX (brief 7.2, 13).** Simple aggregate: `Value USD`, `Weight kg`. Non-additive ratio: `World unit value` (never summed, recomputed
per context; blank where the class is missing). Derived estimate: `Implied volume kg` (value / world unit value, the V1 line). Time intelligence: `Value YoY % (like-for-like)`, `Value 3y avg`. Share with filter-context
manipulation: `Share of world exports` (`ALL(dim_country)`). Data-quality measures: the weight class, `Coverage ... %`, `QA rows out of tolerance`,
`Bilateral vs world total`. Calculated columns: none, on purpose (every derived number depends on the filter context, so it is a measure).
Not yet covered: KPI with a target (gauge), rolling 12-month average (dropped by D14), volatility (needs IOC data, M5).

**One thing to say out loud:** the D9 class is a measure, not a column. It is recomputed for the reporter, year and flow in view, so it
cannot go stale and needs no extra table (D19). The cost is performance on large visuals; the page has about 1,700 reporter-year-flow keys, which is fine.

---

## Part 12. If you are stuck, send Claude this

Send, in one message:
1. **The exact error text.** Copy it (select the text in the error window and Ctrl+C; if it is not selectable, type it exactly). Do not paraphrase.
2. **Which part and step number**, for example "stuck at 3.8 step 10" or "Checkpoint 5 fails".
3. **A screenshot.** Press **Windows key + Shift + S**, drag a rectangle around the problem (the window with the error, and for relationship or
   query problems also the Queries pane or the Model view), then paste it into the chat with **Ctrl+V**.
4. If it is a number that does not match: the number you see, the number expected (Part 9), and which year is selected in the slicer.

Do not delete a step in Power Query, or edit a `.pq` or `.dax` file, to make an error go away: send the message first.
