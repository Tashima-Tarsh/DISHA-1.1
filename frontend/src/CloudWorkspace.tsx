import { useEffect, useState } from "react";
import { ProductionDashboard } from "./components/ProductionDashboard";
const authOrigin = String(import.meta.env.VITE_CRICKET_LOGIN_ORIGIN || "");
const clientId = String(import.meta.env.VITE_CRICKET_CLIENT_ID || "");
const redirect = () => window.location.origin + "/";
const bytes = (b: Uint8Array) => btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const random = () => bytes(crypto.getRandomValues(new Uint8Array(32)));
type Session = { token: string; expires: number };
type Row = Record<string, unknown>;
type Payload = Record<string, unknown> & { rows?: Row[]; players?: Row[]; error?: string };
let exchange: Promise<Session | null> | undefined;

async function signIn() {
  if (!authOrigin.startsWith("https://") || !clientId) throw new Error("Managed login is not configured.");
  const verifier = random(), state = random();
  const challenge = bytes(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
  sessionStorage.setItem("disha-pkce", JSON.stringify({ verifier, state }));
  const query = new URLSearchParams({ client_id: clientId, response_type: "code", redirect_uri: redirect(), scope: "openid email", code_challenge_method: "S256", code_challenge: challenge, state });
  window.location.assign(authOrigin + "/oauth2/authorize?" + query);
}
async function exchangeCode(): Promise<Session | null> {
  const query = new URLSearchParams(location.search);
  if (!query.has("code") && !query.has("error")) return null;
  const raw = sessionStorage.getItem("disha-pkce");
  sessionStorage.removeItem("disha-pkce");
  history.replaceState(null, "", "/");
  if (query.has("error") || !raw) throw new Error("Sign-in was not completed. Please sign in again.");
  const saved = JSON.parse(raw);
  if (!query.get("state") || saved.state !== query.get("state") || typeof saved.verifier !== "string") throw new Error("Sign-in state mismatch.");
  const res = await fetch(authOrigin + "/oauth2/token", {
    method: "POST", credentials: "omit", cache: "no-store",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ grant_type: "authorization_code", client_id: clientId, code: query.get("code")!, redirect_uri: redirect(), code_verifier: saved.verifier })
  });
  if (!res.ok) throw new Error("Sign-in token exchange failed.");
  const data = await res.json();
  if (typeof data.id_token !== "string" || !Number.isFinite(data.expires_in) || data.expires_in <= 0) throw new Error("Invalid sign-in response.");
  return { token: data.id_token, expires: Date.now() + data.expires_in * 1000 };
}
const button = "rounded-lg bg-emerald-400 px-4 py-2 font-semibold text-slate-950 disabled:opacity-40";
const input = "w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white";
const panel = "rounded-xl border border-slate-700 bg-slate-900 p-5";
function cell(v: unknown): string {
  if (v === null || v === undefined) return "Unavailable";
  return typeof v === "object" ? JSON.stringify(v) : String(v);
}
function Table({ rows }: { rows: Row[] }) {
  if (!rows.length) return <p className="text-slate-400">No matching records.</p>;
  const cols = [...new Set(rows.flatMap(Object.keys))];
  return <div className="max-h-[26rem] overflow-auto"><table className="w-full text-left text-xs"><thead className="sticky top-0 bg-slate-900"><tr>{cols.map(k => <th key={k} className="p-2 text-slate-400">{k.replaceAll("_", " ")}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i} className="border-t border-slate-800">{cols.map(k => <td key={k} className="p-2">{cell(r[k])}</td>)}</tr>)}</tbody></table></div>;
}
export function CloudWorkspace() {
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [matches, setMatches] = useState<Row[]>([]);
  const [match, setMatch] = useState<Row | null>(null);
  const [roster, setRoster] = useState<Row[]>([]);
  const [report, setReport] = useState<Payload | null>(null);
  const [recordId, setRecordId] = useState("");
  const [route, setRoute] = useState("analyze");
  const [json, setJson] = useState("");
  const [player, setPlayer] = useState("");
  const [cutoff, setCutoff] = useState("");
  const [competition, setCompetition] = useState("");
  const [gender, setGender] = useState("male");
  const [format, setFormat] = useState("T20");
  useEffect(() => {
    let active = true;
    exchange ||= exchangeCode();
    exchange.then(s => { if (active) setSession(s); }).catch(e => { if (active) setError(e.message); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    if (!session) return;
    const timer = window.setTimeout(() => { setSession(null); setReport(null); setRoster([]); setMatches([]); setMatch(null); }, Math.max(0, session.expires - Date.now()));
    return () => window.clearTimeout(timer);
  }, [session]);
  async function request(path: string, body?: unknown): Promise<Payload> {
    if (!session || Date.now() >= session.expires) throw new Error("Sign in again.");
    const res = await fetch("/api/" + path, {
      method: body === undefined ? "GET" : "POST",
      headers: { Authorization: session.token, ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
      body: body === undefined ? undefined : JSON.stringify(body), credentials: "omit", cache: "no-store", signal: AbortSignal.timeout(35000)
    });
    if (res.status === 401) { setSession(null); setReport(null); setMatches([]); setRoster([]); setMatch(null); throw new Error("Session rejected. Sign in again."); }
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || data.message || ("Request failed: " + res.status));
    return data;
  }
  async function run(task: () => Promise<void>) {
    setBusy(true); setError(""); setReport(null);
    try { await task(); } catch (e) { setError(e instanceof Error ? e.message : "Request failed"); } finally { setBusy(false); }
  }
  const qs = (v: Record<string, string>) => new URLSearchParams(v).toString();
  function choose(m: Row) {
    setMatch(m); setRoster([]); setPlayer("");
    setCutoff(cell(m.match_date)); setCompetition(cell(m.event_name)); setGender(cell(m.gender)); setFormat(cell(m.match_type));
    void run(async () => { const p = await request("history/match-roster?" + qs({match_id: cell(m.match_id), limit: "100"})); setRoster(p.rows || []); setReport(p); });
  }
  function logout() {
    setSession(null); setReport(null); setMatches([]); setRoster([]); setMatch(null); setJson("");
    location.assign(authOrigin + "/logout?" + qs({client_id: clientId, logout_uri: redirect()}));
  }
  return <main className="min-h-screen bg-slate-950 text-slate-100 p-4 md:p-8">
    <div className="mx-auto max-w-6xl space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4"><div><p className="text-xs tracking-widest text-emerald-400">DISHA / 1.1</p><h1 className="text-2xl font-bold">Cricket intelligence</h1><p className="text-sm text-slate-400">Authenticated historical research · no verified live feed or certified fantasy forecasts</p></div>{session && <button className="rounded-lg border border-slate-600 px-4 py-2" onClick={logout}>Sign out</button>}</header>
      {error && <p role="alert" className="rounded-lg border border-rose-700 p-3 text-rose-300">{error}</p>}
      {!session ? <section className={panel}><h2 className="text-lg font-semibold">Sign in</h2><p className="my-3 text-sm text-slate-400">Use your provisioned Cognito account. Public self-registration is disabled.</p><button className={button} onClick={() => void signIn().catch(e => setError(e.message))}>Continue to secure sign-in</button></section> : <>
      <ProductionDashboard request={request}/>
      <details className="rounded-xl border border-slate-700 bg-slate-900 p-4"><summary className="cursor-pointer font-semibold">Advanced research and system diagnostics</summary><div className="mt-4 space-y-5">
      <section className={panel}><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold">System and model evidence</h2><div className="flex gap-2"><button disabled={busy} className={button} onClick={() => void run(async () => setReport(await request("history/health")))}>Warehouse status</button><button disabled={busy} className={button} onClick={() => void run(async () => setReport(await request("model/models")))}>Model inventory</button></div></div></section>
      <section className={panel}><h2 className="font-semibold">Archived match selection</h2><div className="my-3 grid gap-3 sm:grid-cols-3"><label>From<input className={input} type="date" value={from} onChange={e => setFrom(e.target.value)}/></label><label>To<input className={input} type="date" value={to} onChange={e => setTo(e.target.value)}/></label><button disabled={busy || !from || !to || from > to} className={button} onClick={() => void run(async () => {setMatch(null);setRoster([]);setMatches([]);const p=await request("history/matches?" + qs({from,to,limit:"100"}));setMatches(p.rows || []);})}>Find matches</button></div><div className="max-h-72 overflow-auto">{matches.map(m => <button key={cell(m.match_id)} disabled={busy} className="block w-full border-t border-slate-800 px-2 py-3 text-left hover:bg-slate-800" onClick={() => choose(m)}>{cell(m.match_date)} · {cell(m.teams)} <span className="text-slate-400">· {cell(m.event_name)}</span></button>)}</div>{match && <div className="mt-3 space-y-3"><p className="font-semibold">{cell(match.teams)} · {cell(match.venue)}</p><p className="text-sm text-amber-300">Archive-listed players are not independently confirmed playing XIs.</p><button className={button} disabled={busy} onClick={() => void run(async () => setReport(await request("history/match-result?" + qs({match_id:cell(match.match_id)}))))}>Retrieve recorded result</button><Table rows={roster}/></div>}</section>
      <section className={panel}><h2 className="font-semibold">Dated player opportunity research</h2><div className="my-3 grid gap-3 sm:grid-cols-2"><label>Player ID{roster.length ? <select className={input} value={player} onChange={e => setPlayer(e.target.value)}><option value="">Select archived player</option>{roster.filter(r=>r.player_id).map(r=><option key={cell(r.player_id)} value={cell(r.player_id)}>{cell(r.player_name)} · {cell(r.team)}</option>)}</select>:<input className={input} value={player} onChange={e=>setPlayer(e.target.value)} placeholder="Canonical player ID"/>}</label><label>Exclusive cutoff<input type="date" className={input} value={cutoff} onChange={e=>setCutoff(e.target.value)}/></label><label>Competition<input className={input} value={competition} onChange={e=>setCompetition(e.target.value)}/></label><label>Gender<select className={input} value={gender} onChange={e=>setGender(e.target.value)}><option value="male">Male</option><option value="female">Female</option></select></label><label>Format<select className={input} value={format} onChange={e=>setFormat(e.target.value)}><option>T20</option><option>IT20</option></select></label></div><div className="flex flex-wrap gap-2">{["player-opportunity","over-opportunity","career"].map(r=><button key={r} className={button} disabled={busy||!player||!cutoff||!competition||!["T20","IT20"].includes(format)} onClick={()=>void run(async()=>setReport(await request("history/"+r+"?"+qs({id:player,before:cutoff,gender,format,competition,limit:"100"}))))}>{r.replaceAll("-"," ")}</button>)}</div></section>
      <section className={panel}><h2 className="font-semibold">Research request and result reconciliation</h2><p className="my-2 text-sm text-slate-400">Submit actual evidence using the API contract. Analysis requires a caller-attested fixture and research_only=true; the service does not verify live XI. No fabricated input or rank probability is supplied.</p><select className={input} value={route} onChange={e=>{setRoute(e.target.value);setJson("");}}><option value="analyze">Joint research analysis</option><option value="score">Score evidence</option><option value="actual-result">Reconcile supplied actual results</option></select><label className="block my-3">JSON evidence<textarea className={input+" h-44 font-mono text-xs"} value={json} onChange={e=>setJson(e.target.value)} placeholder="Paste evidence JSON matching the selected endpoint"/></label><button className={button} disabled={busy||!json.trim()} onClick={()=>void run(async()=>{const body=JSON.parse(json);if (!body||Array.isArray(body)||typeof body!=="object") throw new Error("JSON object required");setReport(await request("model/"+route,body));})}>Submit evidence</button></section>
      <section className={panel}><h2 className="font-semibold">Private saved research</h2><p className="my-2 text-sm text-slate-400">Authenticated analyses and supplied results are stored separately. For linked results use the saved analysis record ID and recorded timestamp; this is not independently verified pre-match timing.</p><div className="flex flex-wrap gap-2"><button className={button} disabled={busy} onClick={()=>void run(async()=>setReport(await request("model/records")))}>List saved records</button><input aria-label="Record ID" className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white" value={recordId} onChange={e=>setRecordId(e.target.value)} placeholder="Record ID"/><button className={button} disabled={busy||!/^[a-f0-9]{32}$/.test(recordId)} onClick={()=>void run(async()=>setReport(await request("model/record?"+qs({id:recordId}))))}>Retrieve record</button></div></section>
      {busy&&<p role="status">Retrieving observed data or running research…</p>}
      {report&&<section className={panel}><h2 className="mb-3 font-semibold">API response · provenance included</h2>{report.rows&&<Table rows={report.rows}/>} {report.players&&<Table rows={report.players}/>}<details><summary className="cursor-pointer text-sm text-emerald-300">Complete response and evidence</summary><pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap break-all text-xs">{JSON.stringify(report,null,2)}</pre></details></section>}
      </div></details>
      </>}
    </div>
  </main>;
}
