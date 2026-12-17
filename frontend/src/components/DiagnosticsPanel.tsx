import { useState } from "react";
type Row = Record<string, unknown>;
type Payload = Record<string, unknown>;

export function DiagnosticsPanel({ request }: { request: (path: string) => Promise<Payload> }) {
  const [data, setData] = useState<Record<string, Payload | null>>({explainability: null, pca: null, drift: null, calibration: null});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function load(kind: string) {
    setBusy(true); setError("");
    try {
      setData(previous => ({...previous, [kind]: null}));
      const result = await request("model/" + kind);
      setData(previous => ({...previous, [kind]: result}));
    }
    catch (e) { setError(e instanceof Error ? e.message : "Evidence unavailable"); }
    finally { setBusy(false); }
  }
  const doc = (kind: string): Payload | null => (data[kind]?.document as Payload | undefined) || null;
  const effects = (doc("explainability")?.feature_effects || []) as Row[];
  const pca = doc("pca");
  const drift = doc("drift");
  const features = (drift?.features || []) as Row[];
  const psi = (drift?.psi || []) as Row[];
  return <section className="rounded-xl border border-slate-200 bg-white p-5">
    <h2 className="font-semibold">Model & Data Diagnostics</h2>
    <p className="my-2 text-sm text-slate-600">Read-only research evidence. These diagnostics describe model behavior and data distributions, not predictive accuracy, causality or fantasy certification.</p>
    <div className="flex flex-wrap gap-2">{["explainability","pca","drift","calibration"].map(kind => <button key={kind} disabled={busy} className="rounded-lg bg-[#216448] px-3 py-2 text-sm font-semibold text-white disabled:opacity-40" onClick={() => void load(kind)}>{kind}</button>)}</div>
    {error && <p role="alert" className="mt-3 text-rose-700">{error}</p>}
    {effects.length > 0 && <div className="mt-4"><h3 className="font-semibold text-sm">LightGBM feature drivers</h3><p className="text-xs break-all text-slate-500">Artifact SHA-256: {String(doc("explainability")?.model_sha256)}</p><table className="mt-2 w-full text-left text-xs"><thead><tr><th className="p-2">Feature</th><th className="p-2">Mean |SHAP|</th></tr></thead><tbody>{effects.slice(0, 10).map((row, i) => <tr key={i} className="border-t"><td className="p-2">{String(row.feature)}</td><td className="p-2">{Number(row.mean_abs_shap).toFixed(5)}</td></tr>)}</tbody></table></div>}
    {pca && <div className="mt-4 text-sm"><h3 className="font-semibold">PCA / SVD</h3><p>Explained variance: {JSON.stringify(pca.explained_variance_ratio)}</p><p>Reconstruction RMSE: {String(pca.reconstruction_rmse)}</p><p>Missingness: {JSON.stringify(pca.reference_missingness || pca.missingness || {})}</p></div>}
    {drift && <div className="mt-4 text-sm"><h3 className="font-semibold">Drift monitoring</h3>{features.map((row, i) => {const p = psi[i] || {};const undefinedBins = p.psi === null;return <p key={i}>Feature {i}: K-S {Number(row.statistic).toFixed(3)}, p={Number(row.p_value).toFixed(4)} · {undefinedBins ? "PSI undefined (empty bins)" : `PSI ${Number(p.psi).toFixed(3)}`}</p>})}</div>}
    {doc("calibration") && <div className="mt-4 text-sm"><h3 className="font-semibold">Probability calibration</h3><p>Uncalibrated: {JSON.stringify(doc("calibration")?.uncalibrated)}</p><p>Calibrated: {JSON.stringify(doc("calibration")?.calibrated)}</p></div>}
  </section>;
}
