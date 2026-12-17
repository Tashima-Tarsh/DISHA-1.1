import { useState } from "react";
type Payload = Record<string, unknown>;

export function ResearchAnalystPanel({ request }: { request: (path: string, body?: unknown) => Promise<Payload> }) {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<Payload | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function ask() {
    setBusy(true); setError(""); setResult(null);
    try { setResult(await request("model/ask", {question})); }
    catch (e) { setError(e instanceof Error ? e.message : "Analyst unavailable"); }
    finally { setBusy(false); }
  }
  return <section className="rounded-xl border border-slate-200 bg-white p-5">
    <h2 className="font-semibold">AI Research Analyst</h2>
    <p className="my-2 text-sm text-slate-600">Ask about evidence-backed model diagnostics. Responses are grounded in returned artifacts and include exact hashes; no predictive or causal claims are made.</p>
    <textarea aria-label="Research question" className="h-24 w-full rounded-lg border border-slate-300 p-3" value={question} onChange={e => setQuestion(e.target.value)} placeholder="Ask about SHAP drivers, calibration or drift evidence"/>
    <button disabled={busy || question.trim().length < 3} className="mt-2 rounded-lg bg-[#216448] px-4 py-2 font-semibold text-white disabled:opacity-40" onClick={() => void ask()}>Ask research analyst</button>
    {error && <p role="alert" className="mt-3 text-rose-700">{error}</p>}
    {result && <div className="mt-3 text-sm"><p>{String(result.answer)}</p><h3 className="mt-3 font-semibold">Evidence citations</h3><pre className="mt-1 max-h-40 overflow-auto whitespace-pre-wrap break-all text-xs">{JSON.stringify(result.citations, null, 2)}</pre></div>}
  </section>;
}
