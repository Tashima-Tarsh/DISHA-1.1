# Remaining Blockers & Decisions Requiring User Confirmation

1. **[P0 — Security] Enable GitHub branch protection / ruleset on `main`:** `Tashima-Tarsh/DISHA-1.1` is public and unprotected (`HTTP 404`), while `push` to `main` deploys directly to live AWS. Require PR + all `10` CI checks before merge.
2. **[P1 — External Data] `STR_vs_STA` (`2026-12-31`) Hero11 full Rank/Team PDF:** Not available via Hero11 web UI in our session; needed to parse/merge/retrain `v3`/`v4` and `hero11_full_opponent_rank.json` (`20 → 22` contests).
3. **[P1 — Cost] EC2 `i-010459039afd62e45` (`t3.xlarge`):** Running 24/7 since Dec 11 with `0.75%` avg CPU on idle days (brief spikes only on training days). Confirm if you want it stopped between trainings.
4. **[P1 — Infra / Issue `#320`] `disha-cricket-model-training` Lambda & female dew:** Still has `GENDER="male"` hardcoded writing to legacy `models/v1/`. Decide whether to retire or parameterize.
5. **[P1 — DNS] `disha1-1.thenitishkr.in`:** Public DNS does not resolve to `d1oj5zy7nzcq8v.cloudfront.net` yet (SOA only).
6. **[P2 — Frontend Cleanup & ESLint]:** 5 unreferenced legacy files (`381` lines) and 3 React `setState`-in-effect warnings (`StadiumWebGL.tsx`, `SaaSApp.tsx`, `ScreenshotReview.tsx`) — clean up in a PR with CI `npm run build` / `lint`.
7. **[P3 — Infra Sprawl]:** Duplicate API Gateways (`4n8k6xdumc` vs `majc14mc1m`), `Disha11ChatGPTDiagnostics` Lambda, and idle `disha-cricket-fixture-poller` (`None` 7d invocations).
8. **[Real-Money Economics — Advisory]:** Median Hero11 Mega rake across 14 PDFs is **`19.11%`** (`₹5` = `20.00%`). Even `4` Top-`5%` finishes in `₹49` 200k Megas yielded `-47.48%` historical ROI (`-₹551.23` on `₹1,161`). Favor flatter/smaller contests or paper-tracking before scaling bankroll.
