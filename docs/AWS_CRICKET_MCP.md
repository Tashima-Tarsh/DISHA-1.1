# DISHA cricket MCP evidence integration
Reviewed 2026-12-06. PR #28 is merged. No frontend or DNS change.

## Native read-only server
Install optional package: pip install -e '.[cricket-mcp]'
Configure DISHA_HISTORY_API_URL to the unified IAM-authenticated /v1/history API Gateway URL.
Use an authorized AWS credential chain with least-privilege execute-api:Invoke permissions. Do not put credentials in MCP config, browser or repo. Run: python -m gl_engine.aws_research_mcp
The server registers six historical tools backed by the AWS warehouse. Required exact canonical IDs where applicable, explicit gender and format, exclusive date cutoff, optional competition. Fixed over bands are not revised official powerplay periods. Dismissal taxonomy represents recorded wicket events; bowler view counts credited wickets only. Full-snapshot legacy API aggregates are not safe for earlier retrospective forecasts.

New historical API paths: career, phase, matchup-dated, dismissals, situational, team-form. No new infrastructure; update the existing historical API CloudFormation stack only after CI and approval. No legacy dossier fallback. The old gl_engine/mcp_server.py remains present and is NOT the validated AWS-backed entry point. Its local matchup fallback contains hardcoded dossier records; do not use it for production evidence.

## Actual Athena validation (2026-12-06)
All six representative queries SUCCEEDED on the existing archive through 2026-12-04; exclusive cutoff 2026-12-06, male T20, International League T20.
- career dc1aac81-78a2-46fc-beeb-64363b1e03d0
- phase 4ef35d07-410c-426d-a359-bfd478bf5f68
- matchup 59770c20-2076-468b-9b4f-01a7d1f4065c
- dismissals 9f311482-af23-45b7-aee0-574095330361
- situational 7496146d-d3a9-4f62-baf0-1266f1a80ea8
- team form 4aeff803-008e-473b-8ca9-4268227246c4
Examples: player 57590dbb PI Walter 10 listed appearances, 322 runs, 6 credited wickets; pair 57590dbb / 9de62878 Shadab Khan 24 observed delivery events, 22 legal balls, 22 batter runs across two matches. This is historical data, not a lineup recommendation. No live API deployment or MCP transport acceptance yet.

## External repository audit
MCP Cricket asaraog/mcp-cricket BSD-3-Clause, source revision fce7f7ff7da81595c14a3cc0af6271996c4ee04f: optional reference client gl_engine.external_cricket_reference, disabled by default. Only nine reviewed historical tool names, constrained public arguments, no redirects, timeout, no credential forwarding. Responses untrusted; no independent data/cutoff assurance; never use as automatic model input. Upstream historical DB release is private; public Cricsheet build script available, but DISHA already has a larger warehouse. The hosted endpoint is not independently runtime-tested by this PR. Source's README match-state win model does not account for injuries, weather or team news; no fantasy ranking validation. Do not use unreviewed market, live or prediction-market tools.
Other references reviewed via repository metadata: satnaing/shadcn-admin MIT, marmelab/react-admin MIT, webgl-games/live-3d-cricket MIT, Arnav-Singh-5080/CricScope MIT, MuhammadAsad29/CricIQ MIT, AdvayMandalia422/cricket-win-probability MIT (README description explicitly reports retraction of headline); CRIC-LAB license NOASSERTION, Tee3, AnshulBari/Dashboard, yashaskshetty/cricket-analytics and zacka49/Cricket-dashboard no declared detected license. No code copied from these projects; license and detailed dependency/model review needed before reuse. UI reference preferred Shadcn Admin matching React/Vite; avoid duplicate full dashboards. Cricsheet JSON and registers ODC-BY-1.0, attribution Cricsheet / Stephen Rushe. The external MCP README's license statement differs from the current original source licensing page; follow original source.
Full fantasy calibration, independent live data, actual contest backtesting, and private match-input workflow remain separate release gates. No rank or winnings guarantee.

## Plug-and-play MCP config (Antigravity, Claude Desktop, Cursor, Codex, ChatGPT MCP bridge)
`python -m gl_engine.aws_research_mcp` exposes **13 read-only/pure-validation tools** over stdio (7 AWS-warehouse evidence tools + 6 Grand League/calibration/guard tools: `cricket_calibration_status`, `cricket_spot_size_profile`, `cricket_audit_captain_overs`, `cricket_audit_rank1_blueprint`, `cricket_audit_problem_constraints`, `cricket_select_spot_portfolio`). No DNS or public domain is required.

```json
{
  "mcpServers": {
    "disha-cricket": {
      "command": "python",
      "args": ["-m", "gl_engine.aws_research_mcp"],
      "env": {
        "DISHA_HISTORY_API_URL": "https://74iot0ejmj.execute-api.ap-southeast-2.amazonaws.com/v1/history",
        "AWS_REGION": "ap-southeast-2"
      }
    }
  }
}
```
