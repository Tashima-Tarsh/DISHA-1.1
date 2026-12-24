import { useState } from "react";
import type { ApiRequest, Json } from "./types";
import { parseJsonObject } from "./types";
import { Notice, PageHead, Status } from "./Shell";

const defaultRules = { credit_budget: 100, max_per_side: 7, captain_multiplier: 2, vice_multiplier: 1.5, role_limits: { WK: [1, 4], BAT: [3, 6], AR: [1, 4], BOWL: [3, 6] }, source: "Caller-supplied contest rules" };

export function Lineups({ request, analysis }: { request: ApiRequest; analysis: Json | null }) {
  const [poolText, setPoolText] = useState("[]");
  const [rulesText, setRulesText] = useState(JSON.stringify(defaultRules, null, 2));
  const [mode, setMode] = useState("GL_JOINT");
  const [objective, setObjective] = useState("sole_first");
  const [allowMissingOwnership, setAllowMissingOwnership] = useState(true);
  const [simulateField, setSimulateField] = useState(false);
  const [spots, setSpots] = useState(450000);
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
      const rules = parseJsonObject(rulesText);
      const payload: Json = { analysis_id: analysisId, pool, rules, mode };
      if (mode === "GL_JOINT") {
        payload.objective = objective;
        payload.allow_missing_ownership = allowMissingOwnership;
        if (simulateField) payload.contest_simulation = { spots, seed, allow_missing_ownership: allowMissingOwnership };
      }
      const response = await request("model/lineup", payload);
      setResult(response);
    } catch (e) { setError(e instanceof Error ? e.message : "Lineup generation failed"); }
    finally { setBusy(false); }
  }

  return <>
    <PageHead eyebrow="Constraint-led fantasy construction" title="Lineup studio" description="Apply actual contest rules to the saved match scenario. Every returned XI is checked for credits, roles, side limits and distinct C/VC; predictive rank remains uncalibrated." />
    {!analysis && <Notice tone="amber">Run match analysis first. This service does not replace saved match scenarios with generic player predictions.</Notice>}
    <div className="grid split" style={{ marginTop: 18 }}>
      <section className="panel">
        <div className="panel-head"><div><h2>Contest inputs</h2><p>Actual platform evidence is required for every pool row.</p></div><Status>{mode}</Status></div>
        <div className="stack">
          <div className="field"><label htmlFor="lineup-mode">Lineup mode</label><select id="lineup-mode" value={mode} onChange={e => setMode(e.target.value)}><option value="GL_JOINT">Grand League · joint ceiling</option><option value="SL">Small League · expectation</option></select></div>
          {mode === "GL_JOINT" && <>
            <div className="field"><label htmlFor="lineup-objective">Optimization objective</label><select id="lineup-objective" value={objective} onChange={e => setObjective(e.target.value)}><option value="sole_first">Unique Rank 1</option><option value="shared_first">Rank 1 including ties</option><option value="top_5">Top 5</option><option value="top_10">Top 10</option><option value="top_100">Top 100</option><option value="top_003_percent">Top 0.03%</option></select></div>
            <label className="fine"><input type="checkbox" checked={allowMissingOwnership} onChange={e => setAllowMissingOwnership(e.target.checked)} /> Allow missing C/VC ownership as unknown (diagnostic, not observed)</label>
            <label className="fine"><input type="checkbox" checked={simulateField} onChange={e => setSimulateField(e.target.checked)} /> Include synthetic opponent field</label>
            {simulateField && <div className="grid two"><div className="field"><label htmlFor="contest-spots">Contest entries</label><input id="contest-spots" type="number" min={2} max={10000000} value={spots} onChange={e => setSpots(Number(e.target.value))} /></div><div className="field"><label htmlFor="contest-seed">Random seed</label><input id="contest-seed" type="number" min={0} value={seed} onChange={e => setSeed(Number(e.target.value))} /></div></div>}
          </>}
          <div className="field"><label htmlFor="lineup-pool">Sourced player pool JSON <span className="fine">(required)</span></label><textarea id="lineup-pool" aria-describedby="pool-requirement" value={poolText} onChange={e => setPoolText(e.target.value)} placeholder='[{"id":"canonical-id","name":"Player","side":"A","role":"BAT","credits":8.5,"ownership":20,"captain_ownership":5,"vice_ownership":3,"eligible":true,"source":"actual platform"}]' /><span id="pool-requirement" className="fine">Paste actual platform pool rows; an empty [] cannot generate a lineup.</span></div>
          <div className="field"><label htmlFor="lineup-rules">Contest rules JSON</label><textarea id="lineup-rules" value={rulesText} onChange={e => setRulesText(e.target.value)} /></div>
          <button className="btn primary" disabled={busy || !analysis || poolText.trim() === "" || poolText.trim() === "[]" || !rulesText.trim()} onClick={() => void generate()}>{busy ? "Evaluating legal combinations…" : "Generate research lineup"}</button>
          {error && <Notice tone="error">{error}</Notice>}
        </div>
      </section>
      <section className="panel">
        <div className="panel-head"><div><h2>Selected XI</h2><p>Constraint verification and multiplier assignments.</p></div>{result && <Status>{result.credits ?? "—"} credits</Status>}</div>
        {!result ? <div className="empty">The selected XI and its audit evidence will appear here.</div> : <>
          <div className="notice neutral">C: <strong>{result.players?.find((p: Json) => p.captain)?.name || result.captain}</strong> · VC: <strong>{result.players?.find((p: Json) => p.vice_captain)?.name || result.vice_captain}</strong><br />Saved record: <code>{result.storage?.record_id || "Not persisted"}</code></div>
          <div className="table-wrap" style={{ marginTop: 16 }}><table className="data-table"><thead><tr><th>Player</th><th>Role</th><th>Credits</th><th>Owner</th><th>C/VC</th></tr></thead><tbody>{(result.players || []).map((player: Json) => <tr key={player.id}><td>{player.name}</td><td>{player.role}</td><td>{player.credits}</td><td>{player.ownership ?? "—"}</td><td>{player.captain ? "C · 2x" : player.vice_captain ? "VC · 1.5x" : ""}</td></tr>)}</tbody></table></div>
          <Notice tone="amber">Scenario selection is not an actual contest rank or guaranteed outcome. {result.status || "Research lineup"}</Notice>
          <details style={{ marginTop: 14 }}><summary className="fine">Audit and evidence details</summary><pre className="code-block">{JSON.stringify({ objective: result.objective, constraints_verified: result.constraints_verified, audit_mean: result.audit_mean, audit_quantiles: result.audit_quantiles, scenario_blocks: result.scenario_blocks, limitations: result.limitations }, null, 2)}</pre></details>
        </>}
      </section>
    </div>
  </>;
}
