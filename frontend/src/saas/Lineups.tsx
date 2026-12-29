import { ScreenshotReview } from "./ScreenshotReview";
import { useState } from "react";
import type { ApiRequest, Json } from "./types";
import { parseJsonObject } from "./types";
import { Notice, PageHead, Status } from "./Shell";
import { CoachReasonCards, EliminationLedgerCard, LeverageChart } from "./CoachCharts";

const defaultRules = { credit_budget: 100, max_per_side: 7, captain_multiplier: 2, vice_multiplier: 1.5, role_limits: { WK: [1, 4], BAT: [3, 6], AR: [1, 4], BOWL: [3, 6] }, source: "Caller-supplied contest rules" };

const hero11Rules = { ...defaultRules, role_limits: { WK: [1, 4], BAT: [1, 8], AR: [1, 8], BOWL: [1, 8] }, source: "Hero11 reference only · verify against current contest" };

function buildStarterPool(prepared?: Json | null, analysis?: Json | null): Json[] {
  const fromPrepared = [
    ...(Array.isArray(prepared?.team_a) ? prepared.team_a.map((p: Json) => ({ ...p, side: "A" })) : []),
    ...(Array.isArray(prepared?.team_b) ? prepared.team_b.map((p: Json) => ({ ...p, side: "B" })) : []),
  ];
  if (fromPrepared.length) {
    return fromPrepared.map((p: Json) => ({
      id: p.id,
      name: p.name,
      side: p.side || "A",
      role: p.role ?? null,
      credits: p.credits ?? null,
      ownership: p.ownership ?? null,
      captain_ownership: p.captain_ownership ?? null,
      vice_ownership: p.vice_ownership ?? null,
      eligible: p.eligible ?? null,
      source: p.source || prepared?.source || "Caller-supplied fixture pool",
    }));
  }
  if (Array.isArray(analysis?.players) && analysis.players.length) {
    return analysis.players.map((p: Json) => ({
      id: p.id,
      name: p.name,
      side: p.side ?? null,
      role: p.role ?? null,
      credits: p.credits ?? null,
      ownership: p.ownership ?? null,
      captain_ownership: p.captain_ownership ?? null,
      vice_ownership: p.vice_ownership ?? null,
      eligible: p.eligible ?? null,
      source: "Analysis player pool",
    }));
  }
  return [];
}

export function Lineups({ request, analysis, prepared }: { request: ApiRequest; analysis: Json | null; prepared?: Json | null }) {
  const [poolText, setPoolText] = useState(() => {
    const starter = buildStarterPool(prepared, analysis);
    return starter.length ? JSON.stringify(starter, null, 2) : "[]";
  });
  const [rulesText, setRulesText] = useState(JSON.stringify(defaultRules, null, 2));
  const [mode, setMode] = useState("GL_JOINT");
  const [objective, setObjective] = useState("sole_first");
  const [allowMissingOwnership, setAllowMissingOwnership] = useState(true);
  const [gems, setGems] = useState(false);
  const [portfolio, setPortfolio] = useState(false);
  const [target, setTarget] = useState("");
  const [simulateField, setSimulateField] = useState(false);
  const [spots, setSpots] = useState(450000);
  const [contestId, setContestId] = useState("");
  const [lock, setLock] = useState("");
  const [heroDate, setHeroDate] = useState("");
  const [seed, setSeed] = useState(42);
  const [result, setResult] = useState<Json | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function generate() {
    setBusy(true); setError(""); setResult(null);
    try {
      const analysisId = analysis?.storage?.record_id;
      if (typeof analysisId !== "string" || !analysisId) throw new Error("Run and save match analysis first.");
      const pool = JSON.parse(poolText);
      if (!Array.isArray(pool) || !pool.length) throw new Error("A sourced player pool is required.");
      if (pool.some(p => !p?.role || !p.side || p.credits == null || typeof p.eligible !== "boolean"))
        throw new Error("Supply verified roles, sides, credits and eligibility for every player.");
      const rules = parseJsonObject(rulesText);
      const payload: Json = { analysis_id: analysisId, pool, rules, mode };
      if (mode === "GL_JOINT") {
        payload.include_hidden_gems = gems;
        if (portfolio) payload.portfolio_spots = spots;
        if (target.trim()) payload.target_winning_score = Number(target);
        payload.objective = objective;
        payload.allow_missing_ownership = allowMissingOwnership;
        if (!simulateField && objective !== "sole_first" && objective !== "top_5")
          throw new Error("Enable the opponent field for this rank objective.");
        if (simulateField && objective === "top_10" && contestId.trim()) {
          if (!heroDate || !lock || spots <= 10) throw new Error("Set the Hero11 date, future lock and more than ten spots to track a contest.");
          payload.contest_id = contestId.trim();
        }
        if (simulateField && lock) {
          const time = new Date(lock);
          if (!(time.getTime() > Date.now())) throw new Error("Forecast lock must be in the future.");
          payload.contest_lock_at = time.toISOString();
        }
        if (simulateField) payload.contest_simulation = {
          spots, seed, allow_missing_ownership: allowMissingOwnership,
          ...(heroDate ? { hero11_match_date: heroDate } : {}),
        };
      } else {
        if (pool.some(p => !p.eligible)) throw new Error("Small League requires an entirely eligible analysis pool.");
        payload.ownership_weight = 0;
        payload.pool = pool.map(({ id, side, role, credits, ownership, source }: Json) =>
          ({ id, side, role, credits, ownership, source }));
      }
      const response = await request("model/lineup", payload);
      setResult(response);
    } catch (e) { setError(e instanceof Error ? e.message : "Lineup generation failed"); }
    finally { setBusy(false); }
  }

  return <>
    <PageHead eyebrow="Constraint-led fantasy construction" title="Lineup studio" description="Apply actual contest rules to the saved match scenario. Every returned XI is checked for credits, roles, side limits and distinct C/VC; predictive rank remains uncalibrated." />
    {!analysis && <Notice tone="amber">Run match analysis first. This service does not replace saved match scenarios with generic player predictions.</Notice>}
    <div className="grid split mt-lg">
      <section className="panel">
        <div className="panel-head"><div><h2>Contest inputs</h2><p>Actual platform evidence is required for every pool row.</p></div><Status>{mode}</Status></div>
        <div className="stack">
          <div className="field"><label htmlFor="lineup-mode">Lineup mode</label><select id="lineup-mode" value={mode} onChange={e => setMode(e.target.value)}><option value="GL_JOINT">Grand League · joint ceiling</option><option value="SL">Small League · expectation</option></select></div>
          {mode === "GL_JOINT" && <>
            <div className="field"><label htmlFor="lineup-objective">Optimization objective</label><select id="lineup-objective" value={objective} onChange={e => { setObjective(e.target.value); setSimulateField(true); }}><option value="sole_first">Unique Rank 1</option><option value="shared_first">Rank 1 including ties</option><option value="top_5">Top 5</option><option value="top_10">Top 10</option><option value="top_100">Top 100</option><option value="top_003_percent">Top 0.03%</option></select></div>
            <label className="fine"><input type="checkbox" checked={allowMissingOwnership} onChange={e => setAllowMissingOwnership(e.target.checked)} /> Estimate missing percentages with a dated Hero11 field. Generic fields still require player selection.</label>
            <label className="fine"><input type="checkbox" checked={simulateField} onChange={e => setSimulateField(e.target.checked)} /> Include synthetic opponent field</label>
            <label className="fine"><input type="checkbox" checked={gems} onChange={e => setGems(e.target.checked)} /> Hidden gems and elimination ledger · 22 eligible players with ownership</label>
            <label className="fine"><input type="checkbox" checked={portfolio} onChange={e => setPortfolio(e.target.checked)} /> Diversified portfolio · supply complete ownership and contest size</label>
            <div className="field"><label htmlFor="score-target">Optional score threshold · requires 20 held-out scores</label><input id="score-target" type="number" min="0" step="any" value={target} onChange={e => setTarget(e.target.value)} /></div>
            {simulateField && objective === "top_10" && <label className="field">Hero11 contest ID · optional
              <input value={contestId} maxLength={128} onChange={e => setContestId(e.target.value)} />
              <span className="fine">Track the first saved XI per match against the final leaderboard. Use the official ID and lock time. This does not enter a contest.</span>
            </label>}
            {simulateField && <label className="field">Contest lock · optional ({Intl.DateTimeFormat().resolvedOptions().timeZone})
              <input type="datetime-local" value={lock} onChange={e => setLock(e.target.value)} />
              <span className="fine">Enter the actual lock time to freeze the forecast for later evaluation.</span>
            </label>}
            {simulateField && <label className="field">Hero11 fixture date · optional, after 28 Dec 2026
              <input type="date" min="2026-12-29" value={heroDate} onChange={e => setHeroDate(e.target.value)} />
              <span className="fine">Use the saved match date for fitted Hero11 C/VC weights. Leave blank for generic opponents.</span>
            </label>}
            {(simulateField || portfolio) && <div className="grid two"><div className="field"><label htmlFor="contest-spots">Contest entries</label><input id="contest-spots" type="number" min={2} max={10000000} value={spots} onChange={e => setSpots(Number(e.target.value))} /></div>{simulateField && <div className="field"><label htmlFor="contest-seed">Random seed</label><input id="contest-seed" type="number" min={0} value={seed} onChange={e => setSeed(Number(e.target.value))} /></div>}</div>}
          </>}
          <ScreenshotReview text={poolText} apply={value => { setPoolText(value); setResult(null); }} />
          <div className="field"><label htmlFor="lineup-pool">Sourced player pool JSON <span className="fine">(auto-populated when fixture is prepared)</span></label><textarea id="lineup-pool" aria-describedby="pool-requirement" value={poolText} onChange={e => setPoolText(e.target.value)} placeholder='[{"id":"canonical-id","name":"Player","side":"A","role":"BAT","credits":8.5,"ownership":20,"captain_ownership":5,"vice_ownership":3,"eligible":true,"source":"actual platform"}]' /><span id="pool-requirement" className="fine">Update credits and ownership % from your platform contest before generating.</span></div>
          <div className="grid two">
            <button type="button" className="btn" onClick={() => setRulesText(JSON.stringify(hero11Rules, null, 2))}>Load Hero11 reference</button>
            <button type="button" className="btn" onClick={() => setRulesText(JSON.stringify(defaultRules, null, 2))}>Reset contest rules</button>
          </div>
          <div className="field"><label htmlFor="lineup-rules">Contest rules JSON</label><textarea id="lineup-rules" value={rulesText} onChange={e => setRulesText(e.target.value)} /></div>
          <button className="btn primary" disabled={busy || !analysis || poolText.trim() === "" || poolText.trim() === "[]" || !rulesText.trim()} onClick={() => void generate()}>{busy ? "Evaluating legal combinations…" : "Generate lineup"}</button>
          {error && <Notice tone="error">{error}</Notice>}
        </div>
      </section>
      <section className="panel">
        <div className="panel-head"><div><h2>Selected XI</h2><p>Constraint verification, hidden-gem leverage and coach reasoning.</p></div>{result && <Status>{result.credits ?? "—"} credits</Status>}</div>
        {!result ? <div className="empty">The selected XI, leverage charts, and audit evidence will appear here.</div> : <>
          <div className="notice neutral">C: <strong>{result.players?.find((p: Json) => p.captain)?.name || result.captain}</strong> · VC: <strong>{result.players?.find((p: Json) => p.vice_captain)?.name || result.vice_captain}</strong><br />Saved record: <code>{result.storage?.record_id || "Not persisted"}</code></div>
          {result.forecast_storage && <p>Frozen forecast <code>{result.forecast_storage.record_id}</code></p>}
          {result.modeled_rank_estimate && <div className="notice neutral">
            <strong>Independent simulation audit</strong>
            <p>{result.modeled_rank_estimate.contest_spots} spots · {result.modeled_rank_estimate.model}</p>
            <p>Sole first in {result.modeled_rank_estimate.sole_first} of {result.modeled_rank_estimate.scenarios} scenarios.
              Top ten in {result.modeled_rank_estimate.top_10} of {result.modeled_rank_estimate.scenarios}.
              These counts do not establish future odds.</p>
          </div>}
          {result.modeled_rank_estimate?.ownership_assumptions?.ownership_predictions && <details>
            <summary>Player ownership and opponent field</summary>
            <p>Estimated values carry an asterisk. Unseen players start with the field average. Compare generated shares with the supplied snapshot under audit details.</p>
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Player</th><th>Selected %</th><th>C %</th><th>VC %</th><th>History</th></tr></thead>
              <tbody>{Object.entries(result.modeled_rank_estimate.ownership_assumptions.ownership_predictions as Record<string,Json>).map(([id,p])=><tr key={id}><td>{p.name}</td>
              {["ownership","captain_ownership","vice_ownership"].map(k=><td key={k}>{p[k].toFixed(2)}{p.estimated.includes(k)?"*":""}</td>)}<td>{p.historical_matches}</td></tr>)}</tbody></table></div>
            <pre className="code-block">{JSON.stringify(result.modeled_rank_estimate.ownership_assumptions.marginal_fit,null,2)}</pre>
          </details>}
          {result.probability_forecast?.contest_id && <p>Frozen Hero11 contest {result.probability_forecast.contest_id} · Team record {result.storage.record_id}</p>}
          {result.extreme_performance && <details><summary>BBL extreme performance · {result.extreme_performance.event}</summary>
            <p>Model from {result.extreme_performance.source ?? "package"}. Based on {result.extreme_performance.matches} matches through {result.extreme_performance.through}. The 95th percentile uses simulated fantasy points.</p>
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Player</th><th>Recent games</th><th>Event estimate</th><th>Simulated P95</th></tr></thead>
            <tbody>{result.extreme_performance.players.map((p:Json)=><tr key={p.id}><td>{p.name}</td><td>{p.history}</td><td>{p.event_estimate == null ? "No history" : (p.event_estimate*100).toFixed(1)+"%"}</td><td>{p.simulated_p95.toFixed(1)}</td></tr>)}</tbody></table></div>
          </details>}
          {result.cvc_shortlist && <details><summary>Shortlisted captain pairs · {result.cvc_shortlist.objective}</summary>
            <p>Each pair uses its own XI. Hits use {result.cvc_shortlist.scenarios} selection scenarios. Copies count identical simulated opponents.</p>
            <div className="table-wrap"><table className="data-table"><thead><tr><th>Captain</th><th>Vice</th><th>Hits</th><th>Copies</th><th>Mean rank</th></tr></thead>
              <tbody>{result.cvc_shortlist.pairs.map((p: Json) => <tr key={p.captain + ":" + p.vice_captain}>
                <td>{p.captain_name}</td><td>{p.vice_name}</td><td>{p.objective_hits}</td><td>{p.exact_opponent_copies}</td><td>{p.mean_rank.toFixed(1)}</td>
              </tr>)}</tbody></table></div>
          </details>}
          <CoachReasonCards result={result} />
          <LeverageChart hiddenGems={result.hidden_gems} />
          {result.score_tail && <p>Estimated chance of reaching {result.score_tail.target_winning_score} points under a fitted normal model: {(100 * result.score_tail.estimated_probability).toPrecision(3)}%. This measures score exceedance only. Contest rank remains uncalibrated.</p>}
          {result.gl_strategy && <details><summary>Scenario teams, captain pairs and backups · uncalibrated research</summary><pre className="code-block">{JSON.stringify(result.gl_strategy, null, 2)}</pre></details>}
          {result.gl_portfolio && <details><summary>Research portfolio · {result.gl_portfolio.teams.length} of {result.gl_portfolio.requested_teams} teams</summary><pre className="code-block">{JSON.stringify(result.gl_portfolio, null, 2)}</pre></details>}
          <EliminationLedgerCard elimination={result.elimination_ledger} />
          <div className="table-wrap mt-md"><table className="data-table"><thead><tr><th>Player</th><th>Role</th><th>Credits</th><th>Owner</th><th>C/VC</th></tr></thead><tbody>{(result.players || []).map((player: Json) => <tr key={player.id}><td>{player.name}</td><td>{player.role}</td><td>{player.credits}</td><td>{player.ownership ?? "—"}</td><td>{player.captain ? "C · 2x" : player.vice_captain ? "VC · 1.5x" : ""}</td></tr>)}</tbody></table></div>
          <Notice tone="amber" >Scenario selection is not an actual contest rank or guaranteed outcome. {result.status || "Research lineup"}</Notice>
          <details className="mt-sm"><summary className="fine">Audit and evidence details</summary><pre className="code-block">{JSON.stringify({ marginals: result.modeled_rank_estimate?.marginal_fit_diagnostics, objective: result.objective, constraints_verified: result.constraints_verified, audit_mean: result.audit_mean, audit_quantiles: result.audit_quantiles, hidden_cvc_candidates: result.hidden_cvc_candidates, scenario_blocks: result.scenario_blocks, limitations: result.limitations }, null, 2)}</pre></details>
        </>}
      </section>
    </div>
  </>;
}
