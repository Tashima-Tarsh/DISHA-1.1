# Upstream 16-Repository Source-Code Audit & Integration — 2026-12-30

## 1. Current Production State (Audited After PR #309 & PR #310)

- **`origin/main`:** `3ea04c3` (PR #310 merged `2026-12-30T08:20:42Z`, CI `52710787757` green).
- **AWS Lambda `disha-cricket-model-runtime-Handler-2WZtavKLnTpb:prod`:** version **`158`** (`source=3ea04c3d5be3cd379a32e2fe94ebb9900beeb4e3`, `artifact_sha256=557b462a...`).
- **PR #309:** Activated `duplication_model_v3` (`4,818,909` teams, LOMO AUC `0.8993`, Brier `0.1480`), `rank1_ev_calibrator_v4` (`v3_marginal_7feat_refit_20contests`, Top-100 `0.7255`, Top-10 `0.7578`), `hero11_history_v2.json`, and `hero11_field_duplication.json` (grouped holdout duplicate-share MAE `5.0307 -> 3.4448 pp`).
- **PR #310:** Added `hero11_full_opponent_rank.json` (`4,857,202 / 4,857,202` rows across 20 contests / 19 fixtures, exact `210,941`-entry Team+Ranking join, held-out top-5/top-10 cutoff error reduced `34.46%` / `8.95%`).
- **Intentional honesty gate:** `/readiness` returns `full_fantasy_calibrated: true` (historical receipt scope); `/matchday` and `opponent_rank_calibration.py` deliberately keep `full_fantasy_calibrated: false` / `prospective_rank_probability_calibrated: false` until `20` distinct prospective reconciled fixtures pass.

## 2. Source-Code Inspection Matrix (All 16 Repositories)

| # | Repository | License | Pinned SHA | Disposition & Source-Level Finding |
|---|---|---|---|---|
| 1 | `asaraog/mcp-cricket` | `BSD-3-Clause` | `fce7f7ff7da8` | **Integrated** (`gl_engine/intelligence/elo_par.py` + 1-based phase rule): chronological separate-pool Elo (`K=24`, shrunk `conf=min(g_a,g_b)/(min+20)`), empirical-Bayes `ground -> league -> global` par shrinkage (`K=15`), `ground_key()` normalization, 1-based phase bounds avoiding over-20 omission bug. |
| 2 | `shsiddhant/cricket-warehouse` | `MIT` | `2f18be9052f1` | **Integrated** (`gl_engine/intelligence/order_sequence.py`): exact `MIN(ball_in_innings)` + `(striker=1, non_striker=2)` batting-order & bowling-order window semantics in pure Python (no dbt dependency). |
| 3 | `nsaranga/cricketstats` | `GPL-3.0` | `ba21c484a67d` | **Clean-room math only (ZERO code copied — GPL-3.0)** (`gl_engine/intelligence/pressure_metrics.py`): `first_boundary_ball`, `dot_ball_streaks`, `pressure_3plus` streak resistance/creation. |
| 4 | `mavaali/cricket-mcp` | `NONE` (undeclared) | `20f592f93f50` | **Clean-room design only (ZERO code copied — undeclared license)** (`gl_engine/intelligence/cohort_contrast.py`): bounded descriptive contrast, overlap count, explicit `contrary_cases`, `INSUFFICIENT_EVIDENCE` guard, no causal claim. |
| 5 | `pipeworx-io/mcp-cricsheet` | `MIT` | `ee1634d2a1cc` | **Integrated** (`gl_engine/intelligence/research_graph.py`): paginated `find_matches` and compound `chase_search` (`wickets_remaining`, `balls_remaining`, DLS exclusion). |
| 6 | `tarun7r/cricket-mcp-server` | `MIT` | `c1450fc167a3` | **Skipped scraper** — relies on brittle `googlesearch` + `BeautifulSoup` Cricbuzz HTML scraping; DISHA already has structured provider adapters. |
| 7 | `agno-agi/dash` | `Apache-2.0` | `6d86fca8e85b` | **Integrated** (`gl_engine/intelligence/validated_query_memory.py`): `ValidatedQueryMemory` saving only execution-verified, single-statement read-only `SELECT/WITH` queries with `data_quality_notes` and SHA-256 deduplication. |
| 8 | `motherduckdb/mcp-server-motherduck` | `MIT` | `181ad176d099` | **Integrated** (`gl_engine/intelligence/validated_query_memory.py`): `quote_sql_string`, `quote_sql_identifier`, `validate_read_only_sql` (blocks DDL/DML/COPY/ATTACH/PRAGMA, comments stripped, row/char bounds). |
| 9 | `antvis/mcp-server-chart` | `MIT` | `301379e5ec69` | **Integrated** (`gl_engine/intelligence/chart_specs.py`): validated JSON specs for `histogram`, `boxplot`, `scatter`, `dual-axes`, `bar`. |
| 10 | `microsoft/data-formulator` | `MIT` | `5477f0e23642` | **Integrated** (`gl_engine/intelligence/chart_specs.py`): `disha.derivation-provenance.v1` formula + `source_fields` attached to every chart spec. |
| 11 | `langchain-ai/langgraph` | `MIT` | `8f0eb9294b76` | **Integrated (zero-dep)** (`gl_engine/intelligence/research_graph.py`): `ResearchStateGraph` typed state DAG, conditional routing edges, step checkpointing. |
| 12 | `langchain-ai/deepagents` | `MIT` | `a0d4e8c9654b` | **Integrated (zero-dep)** (`gl_engine/intelligence/research_graph.py`): explicit `plan` checklist tracking and structured artifact handoff across pipeline stages. |
| 13 | `ruc-datalab/DeepAnalyze` | `MIT` | `afc697a11675` | **Integrated safely (NO arbitrary `exec()`)** (`gl_engine/intelligence/research_graph.py`): bounded `max_steps` tool-verified execution loop with explicit termination. |
| 14 | `datalayer/jupyter-mcp-server` | `BSD-3-Clause` | `a04c1dd91fa1` | **Integrated receipt contract** (`CellReceipt` with `inputs_sha256`, `outputs_sha256`, `elapsed_ms`, `status`); heavy live Jupyter daemon intentionally skipped for Lambda compatibility. |
| 15 | `mlflow/mlflow` | `Apache-2.0` | `73773bf17381` | **Integrated alongside existing `scripts/record_bbl_mlflow.py`** (`to_mlflow_run_payload`): emits MLflow-compatible `params/metrics/tags/artifact_sha256` manifest without requiring an external MLflow server. |
| 16 | `modelcontextprotocol/python-sdk` | `MIT` | `528341bdd3b0` | **Upgraded** (`gl_engine/mcp_server.py`): registered 4 new read-only MCP tools (`compute_pressure_metrics`, `validate_read_only_sql`, `build_chart_spec`, `compare_cohort_contrast`). |

## 3. Executed Benchmark on Real Historical Data (`670` BBL Matches)

Evidence receipt: [`docs/evidence/upstream_16_benchmark_20261230.json`](evidence/upstream_16_benchmark_20261230.json).

- **Dataset:** Cricsheet BBL JSON archive (`670` matches, ODC-By-1.0).
- **Chronological OOS Elo (`K=24`, `630` matches after 25-match warmup):**
  - `Perth Scorchers`: **`1624.5`** (`175` games) vs `Sydney Thunder`: **`1443.2`** (`158` games), shrunk feature **`+0.4022`**.
  - Log-loss: **`0.68979`** vs coin baseline `0.69315`; Brier: **`0.24776`** vs `0.25000`. *(Honest interpretation: franchise Elo alone is a weak T20 signal — useful as a feature, never a standalone winner model.)*
- **Hierarchical Empirical-Bayes Par (`K=15`, `25` merged grounds, `645` OOS matches):**
  - Shrunk Perth Stadium par: **`160.7`**.
  - MAE: **`23.153`** vs constant `165` MAE `23.443`.
- **Sequence & Pressure Coverage:** **`540`** player order profiles & **`540`** pressure profiles extracted.
- **Cohort Contrast (Perth vs 621 other grounds):** `160.39` vs `160.80` (`delta = -0.41`), surfacing **`24`** contrary Perth matches (`210`, `177`, `177`, `181`, `182`...).
- **Cricsheet Search:** `49` Perth matches, **`115`** chases won with `>=6` wickets and `>=12` balls remaining.
- **Graph Execution:** `6/6` nodes executed cleanly, deterministic cell receipts & MLflow payload generated (`artifact_sha256: 66eb3bb87c35dd8e2fbab7c0287c6e750b248b011ba1dbc80f7ba86b3f812ddd`).

## 4. Verification & Honest Limitations

- **`7/7` unit tests passed** in `tests/test_upstream_16_integration.py` (stdlib-only, zero new dependencies).
- **`gl_engine/mcp_server.py`** syntax-verified and all 4 new read-only tools verified.
- **No external GPL-3.0 or unlicensed source code copied.**
- **Prospective rank calibration remains `false`** per PR #309/#310 until `20` reconciled live post-lock fixtures accumulate.
