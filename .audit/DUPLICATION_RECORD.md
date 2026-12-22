# Duplication Record — PR #257 (merged) vs follow-up PR

Recorded 2026-12-22 because PR #257 was merged from branch head `f297f4b`,
while the matchday-news commit was pushed afterwards (`43ce833`, rebased on
`f297f4b`). That commit therefore missed the merge. This follow-up PR
recovers it plus the handedness backend. Nothing below is duplicated:
each item appears in exactly one of the two PRs.

## Already merged in PR #257 (in `main` @ c625d4d) — NOT in this PR
| Commit | Content |
|---|---|
| d256767 | Empirical T20 modules, hardcoded-correlation removal, 300-rule registry, joint statistics, scenario classifier, simulator upgrades |
| fecd950 | Learned thresholds, empirical resource table, dew sampling, distance correlation |
| 3101052 | Cricsheet BBL archive + people/venues registers, IPL+BBL refit (1,913 matches) |
| f297f4b | Fix stray syntax corruption in joint statistics |

## In this follow-up PR only (recovered / new)
| Item | Origin |
|---|---|
| `gl_engine/intelligence/matchday_news.py`, `scripts/fetch_matchday_news.py`, `intelligence_tests/test_matchday_news.py`, `data/matchday_news.json` | Cherry-picked from orphaned commit 43ce833 (pushed after #257 merge head) |
| Registry promotions R166–R169, R239–R242 (BLOCKED → IMPLEMENTED_NOT_VERIFIED) | Same cherry-pick (generator + regenerated `.audit/`) |
| `gl_engine/intelligence/player_styles.csv` (203 players), `gl_engine/intelligence/player_styles.py`, `scripts/build_player_styles.py`, `scripts/resolve_player_styles_search.py`, `intelligence_tests/test_player_styles.py` | New this session; handedness backend. Surname-search resolver was stopped after >30 min with no output (SIGTERM) — CSV carries the completed-pass coverage (203 players, Wikipedia infobox + in-repo research data); unresolved initial-style names remain unknown by design |

## Verification of no-duplication
`git ls-tree origin/main` checked before branching: no `matchday_news.py`,
no `player_styles.py`, no `gl_engine/intelligence/player_styles.csv` in main. This PR adds
them exactly once.
