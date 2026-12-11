# DISHA 1.1 — Upstream Capability Matrix

## Repository Evaluation Summary

| Repository | URL | License | Commit SHA | Integration | Primary Algorithms | Relevant Files |
|------------|-----|---------|------------|-------------|-------------------|----------------|
| XIthSense | https://github.com/vincenzo-afk/xithsense | MIT | Local zip (no git history) | PARTIALLY INTEGRATED | PuLP ILP optimizer, captain engine, fantasy points, ingestion parser | `optimizer/lp_optimizer.py`, `optimizer/captain_engine.py`, `optimizer/scoring.py`, `optimizer/constraints.py`, `ingestion/parser.py`, `ingestion/fantasy_points.py`, `backend/services/engine.py` |
| CricketBrain-AI | https://github.com/pradeepverms/CricketBrain-AI | — | NOT INSPECTED | NOT INTEGRATED | — | — |
| Cricket Match Simulator | https://github.com/kpandeymabglesh-1224/cricket-match-simulator | — | NOT INSPECTED | NOT INTEGRATED | — | — |
| Cricket MCP | https://github.com/mavaali/cricket-mcp | — | NOT INSPECTED | NOT INTEGRATED | — | — |
| Fantasy Cricket XGBoost | https://github.com/Akai333/fantasy-cricket-xgboost | — | NOT INSPECTED | NOT INTEGRATED | — | — |
| NFL DFS Tools | https://github.com/chanzer0/NFL-DFS-Tools | — | NOT INSPECTED | NOT INTEGRATED | Tournament simulation, ownership modeling, rank estimation | — |
| OR-Tools | https://github.com/google/or-tools | Apache 2.0 | NOT INSPECTED | PARTIALLY USED | CP-SAT solver | — |
| CatBoost | https://github.com/catboost/catboost | Apache 2.0 | NOT INSPECTED | NOT USED | Gradient boosting | — |
| LightGBM | https://github.com/microsoft/LightGBM | MIT | NOT INSPECTED | NOT USED | Gradient boosting | — |
| XGBoost | https://github.com/dmlc/xgboost | Apache 2.0 | NOT INSPECTED | NOT USED | Gradient boosting | — |
| NumPy | https://github.com/numpy/numpy | BSD 3-Clause | NOT INSPECTED | USED | Numerical computing | — |
| SciPy | https://github.com/scipy/scipy | BSD 3-Clause | NOT INSPECTED | NOT USED | Scientific computing | — |
| Numba | https://github.com/numba/numba | BSD 3-Clause | NOT INSPECTED | NOT USED | JIT compilation | — |
| Polars | https://github.com/pola-rs/polars | MIT | NOT INSPECTED | NOT USED | DataFrame library | — |
| DuckDB | https://github.com/duckdb/duckdb | MIT | NOT INSPECTED | NOT USED | Analytical database | — |
| Scikit-learn | https://github.com/scikit-learn/scikit-learn | BSD 3-Clause | NOT INSPECTED | NOT USED | ML library | — |
| SHAP | https://github.com/shap/shap | MIT | NOT INSPECTED | NOT USED | Explainability | — |
| PyMC | https://github.com/pymc-devs/pymc | Apache 2.0 | NOT INSPECTED | NOT USED | Probabilistic programming | — |

## Upstream Integration Decisions

### XIthSense (MIT — PARTIALLY INTEGRATED)
- **License:** MIT — Permitted to copy and adapt
- **Status:** Core algorithms adapted into `gl_engine/xithsense_integration.py`
- **Adapted components:**
  - PuLP ILP team solver (with local search fallback)
  - Captain/VC selection engine (best/safe/risk)
  - Mode-specific scoring (safe/grand_league/aggressive/small_league)
  - Differential bonus heuristic
  - Dream11 fantasy points calculator
  - Ensemble scoring (ML 40% + human rules 30% + form 20% + live 10%)
- **Not yet adapted:** Historical data ETL pipeline, match simulation, ownership calibration

### Doosra (Proprietary — REFERENCE ONLY)
- **License:** Proprietary (no license granted) — Cannot copy or modify
- **Status:** Architecture patterns reviewed conceptually only
- **No code copied**

### Remaining Upstream Repos — NOT INSPECTED
- CricketBrain-AI, Cricket Match Simulator, Cricket MCP, Fantasy Cricket XGBoost, NFL DFS Tools
- **Reason:** Not accessible from local environment; would require network access to clone/inspect
- **Integration decision:** Independently implement equivalent algorithms where needed

## Mathematical Methods Implemented Independently

1. **Cricket Law Engine** — T20/ODI rules, bowling limits, wicket termination, no consecutive overs
2. **Ball-by-Ball Monte Carlo Simulator** — Delivery outcome probabilities, match state transitions
3. **Batter-Bowler Matchup Engine** — Encounter probabilities, hierarchical shrinkage, empirical Bayes
4. **Correlation Engine** — 22x22 joint distribution, conditional covariance, upper-tail dependence
5. **Ownership/Differential Intelligence** — Leverage, captain leverage, smoothed ownership
6. **Joint Optimization** — CP-SAT + Sample Average Approximation
7. **Competitor Modeling** — Max-entropy field generation, duplication estimation
8. **Backtesting Framework** — Walk-forward validation, leakage prevention

## Research Publications Applied

- A Simulator for Twenty20 Cricket (Wiley) — Delivery outcome modeling
- Simulation-Based Optimisation of Batting Order and Bowling Plans in T20 Cricket (arXiv:2604.13861) — Match-state simulation
- How to Play Fantasy Sports Strategically (INFORMS) — Ownership and tournament optimization
- Picking Winners in Daily Fantasy Sports (arXiv:1604.01455) — Generative models for DFS
- Competing in Daily Fantasy Sports Using Generative Models (Wiley) — Competitor lineup generation

## Known Limitations

1. Upstream repos (CricketBrain-AI, Cricket Match Simulator, Cricket MCP, Fantasy Cricket XGBoost, NFL DFS Tools) not inspected due to no network access
2. No live match data provider integration (ESPN/Cricbuzz) verified
3. No historical Cricsheet data imported to S3 warehouse yet
4. No ML model training (CatBoost/LightGBM/XGBoost) performed yet
5. No backtesting against historical contests completed yet
6. Competitor field modeling uses estimated ownership only

## Recommended Next Steps for Full Implementation

1. Clone and inspect remaining upstream repos when network access available
2. Train CatBoost/LightGBM models on historical Cricsheet data
3. Implement walk-forward backtesting on historical matches
4. Calibrate competitor field model against actual contest results
5. Validate Monte Carlo simulator against real match outcomes
