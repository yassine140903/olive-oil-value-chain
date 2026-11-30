# transform: dbt + DuckDB star schema (M2)

Turns the Comtrade raw layer (`data/raw/`, read-only) into a star schema and exports each mart to Parquet for Power BI.

## Run

From the **repo root** (paths in the models are relative to the working directory, defaults in `dbt_project.yml`):

    uv run python -m oliveoil.build [extra dbt args]

`oliveoil.build` checks first and only then runs `dbt build --project-dir transform --profiles-dir transform`, passing
the extra arguments through (`--select ...`, `--vars ...`, `--full-refresh`) and returning dbt's exit code:

1. **Manifest verification** (same code as the M1 profile): every `ok` line of every run has its file, and the data hash
   and row count match (D5.7). dbt itself checks none of that. Any problem: exit 1, dbt is not started.
2. **Completeness**: every classic request of the world and bilateral plans (`plans.py`, 60 calls) has an ok file in some
   manifest. A slice that failed or was never pulled would otherwise become a full-value "not split by grade"
   remainder line with all tests green. Missing slices are listed, exit 1. (A call that hit the record cap is covered by
   its reporter split.) Audit (plus) requests are out of scope.
3. Creates `data/marts/` (the dbt-duckdb `external` materialization does not).
4. Rebuilds `data/marts/ioc_balance_versions.parquet` with `oliveoil.ioc` (M6, D29): dbt tests it as the source `ioc.ioc_balance_versions`.

Plain `uv run dbt build --project-dir transform --profiles-dir transform` still works, but only once `data/marts/` exists
and without checks 1 and 2 (the dbt test `assert_every_classic_request_has_a_chosen_file` covers the manifest-visible
part of 2: a classic request in a manifest without a chosen file; it cannot see a request no manifest mentions).

- Warehouse: `data/warehouse.duckdb` (gitignored; `profiles.yml` reads it from `OLIVEOIL_WAREHOUSE` when set, as Dagster does). Exports: `data/marts/*.parquet` (gitignored).
- `uv run python -m oliveoil.build --data-root PATH ...` (first argument) runs the same on another folder that holds
  `data/raw/` and receives `data/warehouse.duckdb` and `data/marts/`: for offline tests on a copy.
- Vars (`dbt_project.yml`, override with `--vars '{...}'`): `raw_root` (default `data/raw`), `marts_root` (default
  `data/marts`; build.py only creates the default folder), and the fact year windows `world_year_start` / `world_year_end`
  (2012-2025) and `bilateral_year_start` / `bilateral_year_end` (2023). The windows are used by the fact models, the
  `year_in_window` tests and the reconciliation tests, so they cannot drift. `plans.py` has its own year list for the pull.
- No network, no API calls: only files under `data/raw/` are read, and only the files chosen by `stg_comtrade_ok_files`
  (the raw views build an explicit file list from it at run time, so `dbt compile`/`docs` need that table built first).
- Two tests are `warn`, not errors: the D16 reconciliation cases (HS6 without HS4, HS6 above HS4 by more than 1 USD,
  HS4 weight above the HS6 weight by more than 0.5%). Each warning count is the number of cases.

## Models

| Layer | Model | What |
|---|---|---|
| staging | `stg_comtrade_manifest`, `stg_comtrade_ok_files` | Port of the manifest and `ok_files` logic in `sql/profile/00_setup.sql`: newest good file per request key, empty-file exception. |
| staging | `stg_comtrade_world`, `stg_comtrade_bilateral` | Classic mode only, HS4 and HS6, clean total rows (C00 / motCode 0 / partner2Code 0), value and weight with the D9 weight rules (`reported` / `estimated` / `missing`). Codes as reported. `*_raw` views hold every row of the chosen files. |
| staging | `stg_reference_reporters` | `data/raw/reference/Reporters.json`. |
| intermediate | `int_trade_*_hs4_recon` | Per reporter-[partner-]flow-year-heading: HS4 value/weight against the HS6 sum (D16). |
| marts | `fact_trade_world` | Grain (reporter, commodity, flow, year), years from the `world_year_*` vars: 2012-2025 (D15). |
| marts | `fact_trade_bilateral` | Grain (reporter, partner, commodity, flow, year), years from the `bilateral_year_*` vars: 2023 (D15). Keeps partner 0 (World) rows. |
| marts | `dim_country`, `dim_commodity`, `dim_flow` | Conformed dimensions. No year table (Power Query). `dim_country` holds every known code (`Reporters.json` plus the `country_extras` seed, reference wins on a duplicate), not only the codes used, so the relationships tests on the facts can fail. |
| seeds | `commodity_map`, `country_extras` | Hand-written: commodity grades and descriptions; partner codes missing from `Reporters.json` (World, areas nes, bunkers, ...). |

Facts hold the HS6 lines as reported plus one remainder line per reporter-[partner-]flow-year-heading where the
HS4 value exceeds the HS6 sum by more than 1 USD: commodity code `1509R` / `1510R`, `is_hs4_remainder = true` (D16).
Remainder weight: null and `weight_status = 'missing'` when the key has HS6 lines (the remainder is only part of the
heading); when the key has no HS6 line at all, the remainder is the whole heading and takes the HS4 weight and its
D9 status. In the current data none of the HS4-only keys has a weight, so every remainder weight is null.

## Layer boundary

dbt delivers keys, raw measures, weight status, the remainder line and the tests; Power Query and DAX do the rest: see D17 in `DECISIONS.md`.

## Orchestration (M6)

The same build runs as a Dagster asset graph, one asset per model and seed, every test an asset check: see
`docs/LINEAGE.md` (`uv run dagster dev`). The models that read raw files (`stg_comtrade_manifest`,
`stg_reference_reporters`) sit downstream of the build guards; `src/oliveoil/orchestrate/definitions.py` refuses to load
if a new model reads nothing and is not listed there.
