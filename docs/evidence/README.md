# Caller-attested SIX v REN locked teams

These two JSON files preserve the teams the caller said were locked. They are **not authenticated pre-lock forecasts**.

- Team 1: Rogers C / Dwarshuis VC
- Team 2: Jordan C / Rogers VC

Both use the same 11 player IDs and 83.5 credits. The entry ID, contest ID, exact lock timestamp, official scoring-rule version, final entry count, actual points and completed leaderboard remain unresolved. A later save does not prove that the evidence was captured before lock.

`gl_engine.intelligence.fantasy_evidence` validates the contract and uses the existing immutable record store. Reconciliation requires a loaded immutable team record and binds result match, platform, contest and target entry identity. A known lock must precede the result and follow the saved record timestamp. It reconciles a supplied completed leaderboard using exact Decimal arithmetic for 2x/1.5x multipliers. It never marks the caller-attested evidence independently verified, calibrated or guaranteed.

After settlement, supply each entry's final player base points, target entry ID, complete leaderboard with exact entry count, result timestamp and result source. Do not invent missing values.
