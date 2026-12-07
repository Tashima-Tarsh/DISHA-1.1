import React, { useEffect, useState } from "react";
import { useMatchContext } from "../context/MatchContext";

type Metrics = { log_loss: number; uncalibrated_log_loss: number; frequency_baseline_log_loss: number; brier_multiclass: number };
type ModelStatus = {
  available: boolean; status: string; as_of?: string; counts?: { train: number; calibration: number; test: number };
  metrics?: { test: Metrics }; scope?: string;
};
type Player = { id: string; name: string; side: string; mean: number; variance: number; quantiles: number[] };
type Report = {
  match_id: string; match_date: string; status: string; n_sims: number; coverage: string;
  rule_version: string; source: string; xi_evidence: string; notes: string;
  players: Player[];
};

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail ?? data);
    throw new Error(detail || "Request failed");
  }
  return data as T;
}

export const AIAnalyst: React.FC = () => {
  const { currentMatch } = useMatchContext();
  const matchId = currentMatch.id;
  const [models, setModels] = useState<Record<string, ModelStatus>>({});
  const [count, setCount] = useState<number | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [token, setToken] = useState("");
  const [simulations, setSimulations] = useState(100);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const abort = new AbortController();
    setError("");
    setModels({});
    setCount(null);
    request<{ model_count: number; models: Record<string, ModelStatus> }>("/api/intelligence/status", { signal: abort.signal })
      .then(data => { setModels(data.models); setCount(data.model_count); })
      .catch(err => { if (!abort.signal.aborted) setError(String(err)); });
    return () => abort.abort();
  }, [refresh]);

  useEffect(() => {
    const abort = new AbortController();
    setReport(null);
    setFile(null);
    if (matchId) {
      fetch("/api/intelligence/report/" + encodeURIComponent(matchId), { signal: abort.signal })
        .then(async response => {
          if (response.status === 404) return null;
          if (!response.ok) throw new Error("Stored analysis unavailable");
          return await response.json() as Report;
        })
        .then(data => { if (!abort.signal.aborted) setReport(data); })
        .catch(err => { if (!abort.signal.aborted) setError(String(err)); });
    }
    return () => abort.abort();
  }, [matchId, refresh]);

  const run = async () => {
    if (!file || !token || busy) return;
    setBusy(true);
    setError("");
    setReport(null);
    try {
      if (file.size > 1024 * 1024) throw new Error("Fixture JSON exceeds 1 MB");
      const fixture = JSON.parse(await file.text()) as Record<string, unknown>;
      if (typeof fixture.match_id !== "string" || (matchId && fixture.match_id !== matchId)) {
        throw new Error("The fixture must match the selected workspace");
      }
      const data = await request<Report>("/api/intelligence/analyze?simulations=" + simulations, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
        body: JSON.stringify(fixture)
      });
      setReport(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setToken("");
      setBusy(false);
    }
  };

  return (
    <section className="space-y-5 text-slate-200">
      <div className="flex justify-between items-start gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Cricket intelligence</h1>
          <p className="text-sm text-slate-400">Trained delivery probabilities, chronological evaluation and joint match simulations.</p>
        </div>
        <button type="button" disabled={busy} onClick={() => setRefresh(v => v + 1)} className="px-3 py-2 rounded border border-white/15">Refresh</button>
      </div>
      {error && <p role="alert" className="rounded border border-amber-500/30 p-3 text-amber-300">{error}</p>}
      <div className="grid gap-3 md:grid-cols-2">
        {["male", "female"].map(gender => {
          const m = models[gender];
          return <article key={gender} className="rounded-xl border border-white/10 bg-slate-900 p-4 space-y-2">
            <h2 className="font-semibold capitalize">{gender} delivery model</h2>
            <p className="text-sm">{m?.status ?? "Checking model storage"}</p>
            {m?.available && m.metrics && m.counts ? <>
              <p className="text-xs text-slate-400">Historical evaluation through {m.as_of}</p>
              <dl className="grid grid-cols-2 gap-2 text-sm">
                <dt>Training deliveries</dt><dd>{m.counts.train.toLocaleString()}</dd>
                <dt>Calibration deliveries</dt><dd>{m.counts.calibration.toLocaleString()}</dd>
                <dt>Held-out deliveries</dt><dd>{m.counts.test.toLocaleString()}</dd>
                <dt>Test log loss</dt><dd>{m.metrics.test.log_loss.toFixed(4)}</dd>
                <dt>Baseline log loss</dt><dd>{m.metrics.test.frequency_baseline_log_loss.toFixed(4)}</dd>
                <dt>Test Brier score</dt><dd>{m.metrics.test.brier_multiclass.toFixed(4)}</dd>
              </dl>
              <p className="text-xs text-slate-400">{m.scope}</p>
            </> : <p className="text-xs text-slate-400">Install an evaluated historical model before analyzing a fixture.</p>}
          </article>;
        })}
      </div>
      <div className="rounded-xl bg-slate-900 border border-white/10 p-4 space-y-3">
        <h2 className="font-semibold">Run direct match analysis</h2>
        <p className="text-sm text-slate-400">{count === null ? "Model catalog unavailable" : count + " registered model kernels"} · Confirmed XIs, Cricsheet identities, batting order and bowling attacks must be explicitly supplied. No substitute fixture is generated.</p>
        <p className="text-sm">Selected fixture: {currentMatch.id || "None selected"}</p>
        <form onSubmit={e => { e.preventDefault(); void run(); }} className="grid gap-3">
          <label className="grid gap-1 text-sm">Fixture JSON
            <input key={matchId + ":" + refresh} type="file" accept=".json,application/json" required disabled={busy} onChange={e => setFile(e.target.files?.[0] ?? null)} />
          </label>
          <label className="grid gap-1 text-sm">Administrator token
            <input type="password" autoComplete="off" required value={token} disabled={busy} onChange={e => setToken(e.target.value)} className="p-2 rounded bg-slate-950 border border-white/15" />
          </label>
          <label className="grid gap-1 text-sm">Simulation count
            <input type="number" min={2} max={1000} step={1} required value={simulations} disabled={busy} onChange={e => setSimulations(Number(e.target.value))} className="p-2 rounded bg-slate-950 border border-white/15" />
          </label>
          <button type="submit" disabled={busy || !file || !token || !Number.isInteger(simulations) || simulations < 2 || simulations > 1000}
            className="px-4 py-2 rounded bg-emerald-600 text-white font-semibold disabled:opacity-40">
            {busy ? "Executing simulations…" : "Analyze supplied fixture"}
          </button>
        </form>
      </div>
      {report && (!matchId || report.match_id === matchId) && <article className="rounded-xl border border-white/10 bg-slate-900 p-4 space-y-3">
        <h2 className="font-semibold">Analysis · {report.match_id}</h2>
        <p className="text-sm">{report.status} · {report.n_sims} simulated matches · {report.match_date}</p>
        <p className="text-xs text-slate-400">{report.notes} {report.coverage}</p>
        <p className="text-xs text-slate-400">Fixture source: {report.source} · {report.xi_evidence} · {report.rule_version}</p>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-slate-400"><tr><th>Player</th><th>XI</th><th>Mean</th><th>P10</th><th>Median</th><th>P90</th></tr></thead>
            <tbody>{report.players.map(p => <tr key={p.id} className="border-t border-white/10">
              <td className="py-2">{p.name}</td><td>{p.side}</td><td>{p.mean.toFixed(1)}</td>
              {p.quantiles.map((q,i) => <td key={i}>{q.toFixed(1)}</td>)}
            </tr>)}</tbody>
          </table>
        </div>
        <a href={"/api/intelligence/report/" + encodeURIComponent(report.match_id)} target="_blank" rel="noreferrer" className="text-emerald-300 underline">Open complete persisted report</a>
      </article>}
    </section>
  );
};
