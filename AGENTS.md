# DISHA 1.1 engineering instructions

## Bounded engineering

Follow existing repository and component requirements first. Use karpathy-guidelines and disha-execution under .agents/skills for substantive changes. For simple requests answer directly. Define one observable acceptance check, bound diagnosis to three probes or two minutes, change only the responsible code, then verify. Reuse recent evidence. Parallelize independent reads only when permitted. Never discard local edits.

Use disha-implementation for edits, disha-research for scientific evidence and disha-verification for independent review when delegation is authorized. Keep credentials out of files and responses. Confirm destructive actions, IAM changes, spending and production access. Approval settings never override applicable restrictions. Use exact allowlisted checks only after reviewing the working tree and dependencies.

Use existing DISHA11 research state. Resolve the approved AWS account and region from the operator context. Use gl_research/runs/<match>/<run>/ with checksummed inputs, joint scores, independent evaluation and manifest last. Read a shared run before submitting work. Use conditional creates, never overwrite evidence. On missing inputs or access errors report exact gaps. Do not invent live data, rank probabilities or team selections. For experiments use disha-cricket-research.

Targeted check from the repository root in its trusted environment: `python -m pytest -q intelligence_tests/test_aws_research_mcp.py`. Report the revision, command, result, and limitations. Keep deployment verification separate.

## Universal Grand League research

For every cricket format, follow `docs/GRAND_LEAGUE_RESEARCH_FRAMEWORK.md` for match-specific rules, evidence, uncertainty and release gates. Do not treat legacy credit or role constraints as current verified rules.
