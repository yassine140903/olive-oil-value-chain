# Pipeline lineage (M6)

How the data gets from the two sources to the Power BI report, and what is checked on the way. Decisions: D29 in
`DECISIONS.md`. This layer is not graded (brief §4); the graded `.pbix` reads the Parquet marts and never depends on it.

## Run it

| What | Command (from the repo root) |
|---|---|
| Dagster UI: lineage graph, runs, checks | `uv run dagster dev` then open http://localhost:3000 |
| The whole build, no UI | `uv run dagster job execute -m oliveoil.orchestrate.definitions -j build_pipeline` |
| Same steps without Dagster | `uv run python -m oliveoil.build` |
| Tests (about 1 minute, offline) | `uv run pytest` |
| Regenerate the diagram below | `uv run python -m oliveoil.orchestrate.lineage --write` |
| dbt docs (column-level docs and the dbt graph) | built by the `dbt_docs_site` asset: open `data/reports/dbt_docs/static_index.html` |

Nothing in Dagster calls the Comtrade API. New raw data still lands with `uv run python -m oliveoil.pull <plan>` (free
quota, immutable runs: D4); the `new_raw_run_sensor` (off by default, switch it on in the UI) then starts a rebuild when
a new `run=*` folder appears under `data/raw/`.

## What each step does

1. **Raw landing zone** (`raw/*`, dashed: external). Comtrade JSON responses with a manifest per run, the IOC files,
   `Reporters.json`. Read only.
2. **`comtrade_raw_gate`**: every manifest line marked ok has its file with the right hash and row count, and every
   planned request has a good file (D5.7, D18). If not, the run stops here and dbt never starts.
3. **`ioc_balance_versions`**: PDF and XLS parsing (`oliveoil.ioc`) with its own guards (country rows add up to the
   printed totals, unique grain). Every published version is kept; Power Query picks the newest (D26).
4. **dbt** (`dbt build`): seeds, staging, intermediate, marts. Each dbt test is an asset check on its model:
   grain uniqueness and keys on every model except the two pass-through views of the raw files, the HS4/HS6
   reconciliation as warnings (D16). The IOC table is a dbt source with its own tests (they run in the same
   `dbt build`; Dagster shows them in the run log, not as checks, because no dbt model reads that source).
5. **`powerbi_expected_values`**: `powerbi/reference/expected.sql` (plain SQL, independent of the DAX) over the marts.
   - check `d26_reconciliation_within_tolerance` (blocking): Comtrade 2023 world exports against IOC, +/-10% fixed in
     advance. Current result: -3.7%.
   - check `matches_powerbi_reference` (warning): the numbers equal `powerbi/expected_values.md`, which every visual of
     the `.pbix` was checked against. If a rebuild moves a number on a page, this check names the table.
6. **`dbt_docs_site`**: `dbt docs generate --static`.
7. **`powerbi/olive_oil_trade`** (external): the `.pbix`, refreshed by hand in Power BI Desktop. Power Query and DAX do
   the work D17 leaves to them (names, regions, flags, version choice, unit values).

## Asset graph

Generated from the Dagster definitions; a test fails if it is out of date.

<!-- BEGIN GENERATED: python -m oliveoil.orchestrate.lineage --write -->
24 assets (20 built by Dagster, 4 external, dashed) and 85 asset checks (every dbt test plus the two checks of `powerbi_expected_values`).

```mermaid
flowchart LR
  subgraph raw["Raw landing zone (outside Dagster)"]
    raw__comtrade["raw/comtrade"]:::external
    raw__ioc["raw/ioc"]:::external
    raw__reference["raw/reference"]:::external
  end
  subgraph guards["Build guards"]
    comtrade_raw_gate["comtrade_raw_gate"]
  end
  subgraph ioc["IOC extraction (Python)"]
    ioc_balance_versions["ioc_balance_versions"]
  end
  subgraph dbt_seeds["dbt seeds"]
    commodity_map["commodity_map"]
    country_extras["country_extras"]
  end
  subgraph dbt_staging["dbt staging"]
    stg_comtrade_bilateral["stg_comtrade_bilateral<br/><small>10 checks</small>"]
    stg_comtrade_bilateral_raw["stg_comtrade_bilateral_raw"]
    stg_comtrade_manifest["stg_comtrade_manifest<br/><small>4 checks</small>"]
    stg_comtrade_ok_files["stg_comtrade_ok_files<br/><small>5 checks</small>"]
    stg_comtrade_world["stg_comtrade_world<br/><small>10 checks</small>"]
    stg_comtrade_world_raw["stg_comtrade_world_raw"]
    stg_reference_reporters["stg_reference_reporters<br/><small>2 checks</small>"]
  end
  subgraph dbt_intermediate["dbt intermediate"]
    int_trade_bilateral_hs4_recon["int_trade_bilateral_hs4_recon<br/><small>6 checks</small>"]
    int_trade_world_hs4_recon["int_trade_world_hs4_recon<br/><small>5 checks</small>"]
  end
  subgraph dbt_marts["dbt marts (Parquet for Power BI)"]
    dim_commodity["dim_commodity<br/><small>6 checks</small>"]
    dim_country["dim_country<br/><small>3 checks</small>"]
    dim_flow["dim_flow<br/><small>2 checks</small>"]
    fact_trade_bilateral["fact_trade_bilateral<br/><small>16 checks</small>"]
    fact_trade_world["fact_trade_world<br/><small>14 checks</small>"]
  end
  subgraph checks["Independent checks"]
    powerbi_expected_values["powerbi_expected_values<br/><small>2 checks</small>"]
  end
  subgraph docs["Docs"]
    dbt_docs_site["dbt_docs_site"]
  end
  subgraph serving["Serving (outside Dagster)"]
    powerbi__olive_oil_trade["powerbi/olive_oil_trade"]:::external
  end
  raw__comtrade --> comtrade_raw_gate
  dim_commodity --> dbt_docs_site
  dim_country --> dbt_docs_site
  dim_flow --> dbt_docs_site
  fact_trade_bilateral --> dbt_docs_site
  fact_trade_world --> dbt_docs_site
  commodity_map --> dim_commodity
  stg_comtrade_bilateral --> dim_commodity
  stg_comtrade_world --> dim_commodity
  country_extras --> dim_country
  stg_reference_reporters --> dim_country
  int_trade_bilateral_hs4_recon --> fact_trade_bilateral
  stg_comtrade_bilateral --> fact_trade_bilateral
  int_trade_world_hs4_recon --> fact_trade_world
  stg_comtrade_world --> fact_trade_world
  stg_comtrade_bilateral --> int_trade_bilateral_hs4_recon
  stg_comtrade_world --> int_trade_world_hs4_recon
  raw__ioc --> ioc_balance_versions
  dim_commodity --> powerbi__olive_oil_trade
  dim_country --> powerbi__olive_oil_trade
  dim_flow --> powerbi__olive_oil_trade
  fact_trade_bilateral --> powerbi__olive_oil_trade
  fact_trade_world --> powerbi__olive_oil_trade
  ioc_balance_versions --> powerbi__olive_oil_trade
  dim_commodity --> powerbi_expected_values
  dim_country --> powerbi_expected_values
  dim_flow --> powerbi_expected_values
  fact_trade_bilateral --> powerbi_expected_values
  fact_trade_world --> powerbi_expected_values
  ioc_balance_versions --> powerbi_expected_values
  stg_comtrade_bilateral_raw --> stg_comtrade_bilateral
  stg_comtrade_ok_files --> stg_comtrade_bilateral_raw
  comtrade_raw_gate --> stg_comtrade_manifest
  stg_comtrade_manifest --> stg_comtrade_ok_files
  stg_comtrade_world_raw --> stg_comtrade_world
  stg_comtrade_ok_files --> stg_comtrade_world_raw
  comtrade_raw_gate --> stg_reference_reporters
  raw__reference --> stg_reference_reporters
  classDef external stroke-dasharray: 5 5
```
<!-- END GENERATED -->
