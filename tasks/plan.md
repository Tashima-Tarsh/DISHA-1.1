# Plan: Production Rank-1-Targeted Workflow V1

1. Save the approved module specification and add failing tests for the 89.5-credit failure, participant gates, identity preservation, cold-start reporting and exact candidate arithmetic.
2. Implement `gl_engine/intelligence/production_workflow.py` using the standard library and existing scoring/optimizer contracts.
3. Add `scripts/evaluate_production_workflow.py` to validate supplied scenario artifacts without network calls.
4. Evaluate the saved IND–SL scenario inputs under the 82–83.5 credit interval; record useful candidates and exact omissions/limitations.
5. Run focused and related regression tests, then the full Python suite; review the final diff and secrets.
6. Report operational/tested status separately from predictive qualification. Seek explicit approval before deployment or model promotion.

Verification checkpoints:

- Over-budget, invalid-role, duplicate, unresolved and nonparticipant teams fail before optimization.
- Conditional pre-toss forecasts do not become confirmed XI claims.
- Vaibhav uses scorecard identity `470f446b`; Prabhsimran remains provider-only cold start.
- Existing joint proposal/selection/audit and C=2x/VC=1.5x behavior is reused, not reimplemented.
- No AWS writes, deployment, model change, contest entry or payment action.
