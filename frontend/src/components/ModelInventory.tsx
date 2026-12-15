import { useState } from "react";

export function ModelInventory({ request }: { request: (path: string) => Promise<any> }) {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");
  async function load() {
    setError("");
    try { setData(await request("model/models")); }
    catch (e) { setError(e instanceof Error ? e.message : "Model inventory unavailable"); }
  }
  return <section className="mb-4 rounded-xl border border-slate-200 bg-white p-5" data-testid="model-inventory">
    <div className="flex items-center justify-between gap-3"><div><h2 className="font-semibold">Evaluated model inventory</h2><p className="text-sm text-slate-500">Gender/format-bound artifacts · delivery research, not full fantasy certification</p></div><button className="rounded-lg bg-[#216448] px-4 py-2 font-semibold text-white" onClick={() => void load()}>Load evaluated models</button></div>
    {data && <div className="mt-3 overflow-auto"><table className="w-full text-left text-xs"><thead><tr className="border-b"><th className="p-2">Cohort</th><th className="p-2">Model / as of</th><th className="p-2">Train / calibration / test matches</th><th className="p-2">Test log loss / baseline</th><th className="p-2">Qualification</th></tr></thead><tbody>{Object.entries(data.models || {}).map(([key, row]: [string, any]) => <tr key={key} className="border-t"><td className="p-2 font-semibold">{key}</td><td className="p-2">{row.available ? <>{row.model.version}<br/>{row.model.as_of}</> : row.status}</td><td className="p-2">{row.available ? `${row.model.match_counts.train} / ${row.model.match_counts.calibration} / ${row.model.match_counts.test}` : "—"}</td><td className="p-2">{row.available ? `${row.model.metrics.test.log_loss.toFixed(5)} / ${row.model.metrics.test.frequency_baseline_log_loss.toFixed(5)}` : "—"}</td><td className="p-2">{row.available ? "RESEARCH_ONLY" : "UNAVAILABLE"}</td></tr>)}</tbody></table><p className="mt-2 text-xs text-slate-600">Delivery-level holdout evidence is not full-match, fantasy-point, or contest-rank calibration. Fixture inputs must postdate each model's evaluation cutoff.</p></div>}
    {error && <p role="alert" className="mt-2 text-sm text-rose-700">{error}</p>}
  </section>;
}
