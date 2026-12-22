import { useState } from "react";
import { discoveryMatches } from "../providerContract";
import { sourceReportedFixture, attestSourceFixture } from "./xiEvidence";

type Row = Record<string, any>;
type Request = (path: string, body?: unknown) => Promise<any>;
type Props = { request: Request };
const input = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900";
const button = "rounded-lg bg-[#216448] px-4 py-2 font-semibold text-white disabled:opacity-40";

function detailPlayers(detail: Row | null) {
  const value=detail?.playing_xi;
  if (!value || typeof value !== "object") return [];
  if (Array.isArray(value.teamPlayers)) return value.teamPlayers.filter((team: Row) => team.type === "PLAYING").map((team: Row) => ({
    team: team.team.longName || team.team.name,
    players: (team.players || []).map((entry: Row) => ({id: String(entry.player.id), name: entry.player.longName || entry.player.name, provider_id: String(entry.player.id), canonical_id: null, role:null})),
  }));
  return Object.entries(value).filter(([, players])=>Array.isArray(players)).map(([team, entries])=>({
    team, players:(entries as Row[]).map(p=>({id:String(p.id),name:p.name||p.longName,provider_id:String(p.provider_id||p.id),canonical_id:p.canonical_id||null,role:p.role||null})),
  }));
}

/** Actual provider fixtures and research-only match execution. No identity inference. */
export function FixtureResearchWorkflow({ request }: Props) {
  const [fixtures, setFixtures] = useState<Row[]>([]);
  const [fixture, setFixture] = useState<Row | null>(null);
  const [detail, setDetail] = useState<Row | null>(null);
  const [analysis, setAnalysis] = useState<Row | null>(null);
  const [teams, setTeams] = useState<Row>({});
  const [fixtureJson, setFixtureJson] = useState("");
  const [poolJson, setPoolJson] = useState("[]");
  const [competition, setCompetition] = useState("");
  const [rulesJson, setRulesJson] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [sourceReady, setSourceReady] = useState(false);
  const [humanAttested, setHumanAttested] = useState(false);

  async function run(task: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await task(); } catch (e) { setError(e instanceof Error ? e.message : "Request failed"); }
    finally { setBusy(false); }
  }
  async function discover() {
    await run(async () => {
      const result = await request("model/fixtures");
      setFixtures(discoveryMatches(result)); setFixture(null); setDetail(null); setAnalysis(null); setTeams({}); setFixtureJson(""); setSourceReady(false); setHumanAttested(false);
    });
  }
  async function select(value: string) {
    const selected = fixtures.find(item => item.fixture_id === value) || null;
    setFixture(selected); setDetail(null); setAnalysis(null); setTeams({}); setError(""); setFixtureJson(""); setPoolJson("[]"); setCompetition(selected?.event_name || ""); setSourceReady(false); setHumanAttested(false);
    if (!selected) return;
    await run(async () => {
      const result = await request("model/fixtures?" + new URLSearchParams({provider: selected.provider, provider_id: selected.provider_id}));
      setDetail(result);
      const xi = detailPlayers(result);
      const toss = result.toss || {};
      const winner = toss.winner || toss.winner_team;
      const format = result.format || selected.format;
      const gender = result.gender || selected.gender;
      const imported = sourceReportedFixture({
        matchId: selected.fixture_id, matchDate: selected.match_date, gender, format,
        venue: selected.venue, source: result.source_url || selected.match?.source_url || selected.match?.source,
        tossWinner: winner, tossDecision: toss.decision,
        fresh: !selected.match?.stale && selected.match?.detail_status === "SOURCE_RETRIEVED" && result.status === "SOURCE_RETRIEVED",
        teams: xi.map((team: Row) => ({ team: team.team, players: team.players.map((p: Row) => ({ id: p.canonical_id, name: p.name, role: p.role })) })),
      });
      setSourceReady(imported.readyForReview);
      if (imported.fixture) setFixtureJson(JSON.stringify(imported.fixture, null, 2));
      setNotice(imported.readyForReview ? "Source-reported XI and toss loaded for review. Explicitly confirm them before final analysis." : xi.length===2 ? "Provider XI loaded; some canonical identities, roles, toss or current evidence are unresolved." : "Provider fixture loaded; complete playing XI evidence is not yet available.");
    });
  }
  async function analyze() {
    await run(async () => {
      const parsed = JSON.parse(fixtureJson);
      if (!humanAttested) throw new Error("Explicitly confirm the source-reported XI and toss first.");
      if (parsed.xi_status === "source_reported_xi") throw new Error("Use the confirmation button to attest the imported XI and toss.");
      if (!competition.trim()) throw new Error("Explicit competition required.");
      const payload = {fixture: parsed.fixture || parsed, competition: competition.trim(), model_candidate: "auto", simulations: 30, seed: 42, research_only: true};
      let result = await request("model/matchday", payload);
      for (let attempt = 0; result.specialist_runtime?.status === "worker_pending" && attempt < 4; attempt++) {
        setNotice("Trained model inference is running.");
        await new Promise(resolve => setTimeout(resolve, 2000));
        result = await request("model/matchday", payload);
      }
      if (result.specialist_runtime?.status === "worker_pending") throw new Error("Trained model worker is still processing. Retry analysis.");
      setAnalysis(result); setTeams({});
      setNotice(`Match analysis ${result.storage?.record_id || "not persisted"} executed using ${result.specialist_runtime?.applied ? "trained specialist ensemble" : result.research_model_binding?.id || "incumbent"}. ${result.specialist_runtime && !result.specialist_runtime.applied ? "Specialist status: "+result.specialist_runtime.status : ""}`);
    });
  }
  async function lineup(mode: "GL_JOINT" | "SL") {
    await run(async () => {
      if (!analysis?.storage?.record_id) throw new Error("A persisted analysis record is required.");
      const pool = JSON.parse(poolJson);
      if (!rulesJson.trim()) throw new Error("Explicit sourced contest rules required.");
      const rules = JSON.parse(rulesJson);
      const common = {analysis_id: analysis.storage.record_id, mode, rules};
      const payload = mode === "GL_JOINT"
        ? {...common, pool}
        : {...common, pool: pool.map((p: Row) => ({id:p.id, role:p.role, credits:p.credits, ownership:p.ownership, side:p.side, source:p.source})), ownership_weight:0};
      const result = await request("model/lineup", payload);
      setTeams(current => ({...current, [mode]: result}));
      setNotice(`${mode} research team ${result.storage?.record_id || "not persisted"} saved. Legality is structural; predictive and contest calibration are not certified.`);
    });
  }
  const xi = detailPlayers(detail);
  return <section className="rounded-xl border border-slate-200 bg-white p-5" data-testid="fixture-research-workflow">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><h2 className="font-semibold">Fixture to research team</h2><p className="text-sm text-slate-500">Real provider fixtures · canonical evidence required · RESEARCH ONLY</p></div>
      <button className={button} disabled={busy} onClick={() => void discover()}>Discover fixtures</button>
    </div>
    <div className="my-3 grid gap-3 md:grid-cols-2">
      <select aria-label="Discovered fixture" className={input} value={fixture?.fixture_id || ""} onChange={event => void select(event.target.value)}>
        <option value="">Select a discovered fixture</option>
        {fixtures.map(item => <option key={item.fixture_id} value={item.fixture_id}>{item.match_date} · {item.teams.join(" v ")} · {item.event_name}</option>)}
      </select>
      <div className="text-sm text-slate-600">{fixture && <span>Fixture ID: <code>{fixture.fixture_id}</code> · {fixture.format} · {cellGender(fixture.gender)}</span>}</div>
    </div>
    {detail && <div className="space-y-3 rounded-lg border border-slate-200 p-3">
      <p className="text-sm"><strong>Toss:</strong> {detail.toss ? `${detail.toss.winner || detail.toss.winner_team} · ${detail.toss.decision}` : "Not available"}</p>
      {xi.length ? xi.map((team: Row) => <div key={team.team}><h3 className="text-sm font-semibold">{team.team} · provider-reported XI</h3><ul className="grid gap-1 text-xs md:grid-cols-2">{team.players.map((player: Row) => <li key={player.provider_id}>{player.name} <span className="text-amber-700">Source ID: {player.provider_id}; {player.canonical_id ? "Cricsheet: "+player.canonical_id : "canonical ID unresolved"}</span></li>)}</ul></div>) : <p className="text-sm text-amber-700">No complete provider playing XI is available.</p>}
      <p className="text-xs text-slate-600">Provider XI/toss is source evidence, not independent confirmation. Official platform roles and canonical IDs must be verified before a team can be generated.</p>
    </div>}
    <details className="mt-3"><summary className="cursor-pointer text-sm font-semibold">Run caller-attested T20 / ODI matchday analysis</summary>
      <p className="my-2 text-xs text-slate-600">Use canonical Cricsheet IDs, sourced player roles and explicit caller-attested XI/toss. Generic T20 and ODI do not model replacement players. Unknown or ambiguous identities fail closed.</p>
      <label className="block text-xs mb-2">Competition (e.g. IPL, ILT20 or ODI)<input aria-label="Competition" className={input} value={competition} onChange={event => setCompetition(event.target.value)} /></label>
      <textarea aria-label="Research fixture JSON" className={input + " h-40 font-mono text-xs"} value={fixtureJson} onChange={event => { setFixtureJson(event.target.value); setHumanAttested(false); }} placeholder='{"match_id":"...","match_date":"2026-12-15","gender":"male","format":"T20","source":"...","xi_confirmed":true,"batting_first_confirmed":true,"team_a":[...],"team_b":[...]}' />
      {sourceReady && <button type="button" className={button + " mt-2"} disabled={busy || humanAttested} onClick={() => {
        const parsed = JSON.parse(fixtureJson);
        setFixtureJson(JSON.stringify(attestSourceFixture(parsed, true), null, 2));
        setHumanAttested(true); setNotice("Caller attestation recorded for the imported XI and toss.");
      }}>I confirm the imported XI and toss using the supplied source</button>}
      <button className={button + " mt-2"} disabled={busy || !fixtureJson.trim() || !competition.trim() || (sourceReady && !humanAttested)} onClick={() => void analyze()}>Run and save research analysis</button>
    </details>
    {analysis && <div className="mt-3 space-y-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm">
      <p><strong>Analysis ID:</strong> <code>{analysis.storage?.record_id || "NOT_PERSISTED"}</code></p>
      <p>{analysis.status || "RESEARCH_UNCALIBRATED"} · {analysis.n_sims ?? "unknown"} simulations · {analysis.audited_innings ?? "unknown"} audited innings.</p>
      <label className="block text-xs">Sourced player pool (22 canonical IDs, names, side, role, credits, eligible, ownership, captain_ownership, vice_ownership, source)
        <textarea aria-label="Lineup player pool JSON" className={input + " h-28 font-mono"} value={poolJson} onChange={event => setPoolJson(event.target.value)} />
      </label>
      <label className="block text-xs">Sourced contest rules JSON (credit_budget, max_per_side, role_limits, captain_multiplier, vice_multiplier, source; exact_credit_targets or min_credits / max_credits for joint mode)
        <textarea aria-label="Contest rules JSON" className={input + " h-28 font-mono"} value={rulesJson} onChange={event => setRulesJson(event.target.value)} />
      </label>
      <div className="flex gap-2"><button className={button} disabled={busy || poolJson.trim() === "[]" || !rulesJson.trim() || (analysis.audited_innings ?? 0) < 48} onClick={() => void lineup("GL_JOINT")}>Run joint GL research</button><button className={button} disabled={busy || poolJson.trim() === "[]" || !rulesJson.trim()} onClick={() => void lineup("SL")}>Generate SL research (SL rules)</button></div>
    </div>}
    {Object.entries(teams).map(([mode, team]: [string, any]) => <div key={mode} className="mt-2 rounded-lg border border-slate-200 p-3 text-sm"><strong>{mode} saved team:</strong> <code>{team.storage?.record_id}</code><p>{team.players?.length || 0} players · C {team.players?.find((p: Row) => p.captain)?.name || "assigned"} · VC {team.players?.find((p: Row) => p.vice_captain)?.name || "assigned"}</p><pre className="max-h-40 overflow-auto text-xs">{JSON.stringify(team.players, null, 2)}</pre>{team.player_score_profiles && <details><summary>Audit-block player profiles — descriptive, not calibrated</summary><pre className="max-h-60 overflow-auto text-xs">{JSON.stringify(team.player_score_profiles, null, 2)}</pre></details>}</div>)}
    {notice && <p role="status" className="mt-3 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900">{notice}</p>}
    {error && <p role="alert" className="mt-3 rounded-lg border border-rose-700 p-3 text-sm text-rose-700">{error}</p>}
    {busy && <p role="status" className="mt-2 text-sm">Executing authenticated request…</p>}
  </section>;
}
function cellGender(value: unknown) { return value === null || value === undefined ? "gender not supplied" : String(value); }
