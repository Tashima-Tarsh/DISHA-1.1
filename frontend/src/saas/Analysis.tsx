import { Suspense, lazy, useState } from "react";
import type { ApiRequest, Json } from "./types";
import { parseJsonObject } from "./types";
import { matchdayResult } from "./matchday";
import { Notice, PageHead, Status } from "./Shell";
import { CeilingRangeChart, CoachReasonCards, EnsembleBreakdown } from "./CoachCharts";

const StadiumWebGL = lazy(() => import("../components/StadiumWebGL").then(m => ({ default: m.StadiumWebGL })));

export function Analysis({ request, prepared, onAnalysis, onContinue }: { request: ApiRequest; prepared: Json | null; onAnalysis: (value: Json) => void; onContinue: () => void }) {
  const [fixtureText, setFixtureText] = useState(prepared ? JSON.stringify(prepared, null, 2) : "");
  const [competition, setCompetition] = useState(String(prepared?.competition || ""));
  const [simulations, setSimulations] = useState(30);
  const [progress, setProgress] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Json | null>(null);
  const [error, setError] = useState("");
  const [show3D, setShow3D] = useState(false);
  const jsonError = (() => {
    if (!fixtureText.trim()) return "Fixture JSON is required.";
    try { parseJsonObject(fixtureText); return ""; }
    catch { return "Invalid JSON object. Correct it before running analysis."; }
  })();

  async function run() {
    setBusy(true); setError(""); setResult(null); setProgress("Running scenario…");
    try {
      if (!confirmed) throw new Error("Confirm the XI and toss before running final analysis.");
      const fixture = parseJsonObject(fixtureText);
      if (fixture.xi_confirmed !== true || fixture.batting_first_confirmed !== true) throw new Error("Fixture must be explicitly caller-attested.");
      if (!competition.trim()) throw new Error("Competition is required.");
      const response = await matchdayResult(request, { fixture, competition: competition.trim(), model_candidate: "auto", simulations, seed: 42, research_only: true }, () => setProgress("Trained model inference is running…"));
      setResult(response); onAnalysis(response);
    } catch (e) { setError(e instanceof Error ? e.message : "Analysis failed"); }
    finally { setBusy(false); setProgress(""); }
  }

  const players = Array.isArray(result?.players) ? result.players : [];
  const venueLabel = String(prepared?.venue || "Matchday Venue");

  return <>
    <PageHead
      eyebrow="Caller-attested scenarios"
      title="Match analysis"
      description="Run a bounded joint scenario using confirmed XI and toss evidence. Model estimates remain separate from observed match facts."
      actions={<button type="button" className="btn" onClick={() => setShow3D(v => !v)}>{show3D ? "Hide 3D venue" : "View 3D venue"}</button>}
    />
    {show3D && (
      <section className="panel mb-lg">
        <div className="panel-head"><div><h2>3D Venue: {venueLabel}</h2><p>Interactive pitch and boundary sightline preview.</p></div></div>
        <div className="stadium-stage">
          <Suspense fallback={<div className="empty">Loading 3D stadium…</div>}>
            <StadiumWebGL initialCamera="broadcast" venueName={venueLabel} />
          </Suspense>
        </div>
      </section>
    )}
    {!prepared && !fixtureText && <Notice>Use Fixture workspace to prepare a source-reported XI, or paste an explicitly attested fixture JSON below.</Notice>}
    <div className="grid split mt-lg">
      <section className="panel">
        <div className="panel-head"><div><h2>Scenario configuration</h2><p>Confirmed input, bounded computation, reproducible seed.</p></div><Status tone="warn">Scenario analysis</Status></div>
        <div className="stack">
          <div className="form-grid"><div className="field"><label htmlFor="analysis-competition">Competition</label><input id="analysis-competition" value={competition} onChange={e => setCompetition(e.target.value)} placeholder="e.g. IPL, ILT20 or ODI" /></div><div className="field"><label htmlFor="analysis-sims">Joint scenarios (2–50)</label><input id="analysis-sims" type="number" min={2} max={50} value={simulations} onChange={e => setSimulations(Number(e.target.value))} /></div></div>
          <Notice>Public analysis uses the available historical delivery model. Trained ensemble and individual specialist requests require the IAM-authenticated API.</Notice>
          <div className="field"><label htmlFor="fixture-json">Caller-attested fixture JSON</label><textarea id="fixture-json" aria-invalid={!!jsonError} aria-describedby="fixture-json-error" value={fixtureText} onChange={e => { setFixtureText(e.target.value); setConfirmed(false); }} placeholder="Paste a complete fixture with confirmed XI and toss" /><span id="fixture-json-error" className={jsonError ? "notice error" : "fine"}>{jsonError || "Valid JSON object."}</span></div>
          <label className="check-row"><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />I confirm the XI and batting-first evidence in this fixture.</label>
          <button className="btn primary" disabled={busy || !!jsonError || !competition.trim() || simulations < 2 || simulations > 50} onClick={() => void run()}>{busy ? progress : "Run match analysis"}</button>
          {error && <Notice tone="error">{error}</Notice>}
        </div>
      </section>
      <section className="panel">
        <div className="panel-head"><div><h2>Scenario output</h2><p>Saved record, charts and coach reasoning.</p></div>{result && <Status>{result.status || "Complete"}</Status>}</div>
        {!result ? <div className="empty">No analysis has run. Results will appear here with a persisted record ID, ceiling charts, and coach reasoning.</div> : <>
          <Notice>Analysis ID: <code>{result.storage?.record_id || "Not persisted"}</code><br />{result.n_sims ?? "Unknown"} scenarios · {result.audited_innings ?? "Unknown"} audited innings.</Notice>
          {result.specialist_runtime && <Notice tone={result.specialist_runtime.applied ? undefined : "amber"}>Delivery worker: {result.specialist_runtime.status}{result.specialist_runtime.applied ? " · Trained fixture prediction applied" : " · Trained fixture prediction not applied"}</Notice>}
          <EnsembleBreakdown ensemble={result.specialist_ensemble} />
          <CoachReasonCards players={players} result={result} />
          <CeilingRangeChart players={players} />
          <div className="table-wrap mt-md"><table className="data-table"><thead><tr><th>Player</th><th>Mean</th><th>P10</th><th>Median</th><th>P90</th></tr></thead><tbody>{players.map((player: Json) => <tr key={player.id}><td>{player.name}</td><td>{Number(player.mean).toFixed(2)}</td><td>{player.quantiles?.[0]?.toFixed?.(2) ?? "—"}</td><td>{player.quantiles?.[1]?.toFixed?.(2) ?? "—"}</td><td>{player.quantiles?.[2]?.toFixed?.(2) ?? "—"}</td></tr>)}</tbody></table></div>
          <button className="btn primary mt-md" disabled={!result.storage?.record_id} onClick={onContinue}>Continue to lineups</button>
          <p className="fine mt-sm">These are model-scenario distributions, not actual fantasy points, player rankings or contest outcomes. Continue to Lineups to supply actual contest constraints.</p>
        </>}
      </section>
    </div>
  </>;
}
