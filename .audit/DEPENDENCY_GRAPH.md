# Dependency Graph

## Internal `gl_engine/` Graph (Static AST Scan)
- **Nodes with internal imports:** `177` modules
- **Total internal import edges:** `495`
- **Top 15 most-imported internal targets (hub modules):**
  1. `delivery` (`43` importers)
  2. `models` (`36`)
  3. `provenance` (`12`)
  4. `research_records` (`12`)
  5. `universal_engine` (`11`)
  6. `evidence` (`11`)
  7. `official_scoring` (`10`)
  8. `pipeline` (`9`)
  9. `roster_safety` (`8`)
  10. `db_paths` (`8`)
  11. `config` (`7`)
  12. `ball_simulator` (`7`)
  13. `match_catalog` (`6`)
  14. `player_battles_mcp` (`6`)
  15. `lineup_research` (`6`)

## Cross-Package & External Boundaries
- `gl_engine` → `training` (`41` refs; packaged in Lambda zip via `infra/aws/build_runtime.sh`)
- `gl_engine/api_v1.py` → `edgeforge` (`1` ref; compat layer)
- `ci.yml` → `dream11-edge/tests/test_families.py` (separate editable install in CI)
- `legacy_bbl/` and `research_skills/`: **0 remaining refs** (purged in PR `#328`)

## Frontend Dependency Scan (`frontend/src/`, `90` `.ts/.tsx` files, `21,066` lines)
- **Unreferenced `.ts/.tsx` candidates (`5` files, `381` lines):**
  - `frontend/src/CloudWorkspace.tsx` (`83` lines)
  - `frontend/src/components/CricketIntelligencePlatform.tsx` (`167` lines)
  - `frontend/src/components/ProviderEvidence.tsx` (`27` lines)
  - `frontend/src/components/ResearchAnalystPanel.tsx` (`23` lines)
  - `frontend/src/context/managedAuth.ts` (`81` lines)
- **`package.json` false-positive note:** `@tailwindcss/vite`, `tailwindcss`, and `@tesseract.js-data/eng` show `0` JS/TS string imports because they are Vite/CSS/runtime-asset packages — do NOT uninstall without verifying `vite build`.
