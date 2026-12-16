# Historical replay upstream implementation

Independent implementation of reviewed concepts, not copied upstream applications:

- SimCricketX (Apache-2.0): https://github.com/Manishrdy/SimCricketX — engine/cricket_math.py blob 9299a070aa938ed48db34e67dd7376799ecaff59. Use authoritative legal-ball counts, not an over-number approximation.
- CricVerse (MIT): https://github.com/TheJaiv/CricVerse — engine/ball_record.py blob ed628fc5c35db6d0784b26066bc34773b7bb4586. Opt-in observed delivery records without changing the primary output.

Implemented in gl_engine/historical_replay.py; regression tests in intelligence_tests/test_upstream_replay_accounting.py. A maiden now requires a complete legal set, one bowler, zero conceded runs and no unsupported events. Optional replay facts preserve source sequence, legal count, observed delivery runs, raw extras and dismissals. Default output contract is preserved. This is not a new simulator; no extra service, package, credentials or model training. Source-listed participation and unknown run-out attribution remain existing limitations. Super overs remain excluded by the pre-existing replay policy and the ledger declares regular-innings scope. Delivery runs are the sum of recorded delivery events, not a claim of full innings penalty-run accounting. Full upstream integration, scientific qualification and deployment are not claimed.

Additional source: https://github.com/asaraog/mcp-cricket — internal/history/wides_test.go (blob 0e66323690594544079f12b529b69ab89c3daee7). Independently correct the shared event ledger to distinguish batter balls faced from legal bowling deliveries. New targeted regression in test_complete_events.py. Existing scorecard artifacts have not been regenerated or requalified. No upstream code copied.
