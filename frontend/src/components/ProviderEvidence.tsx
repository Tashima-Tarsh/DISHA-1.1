import { useState } from "react";
type Row = Record<string, unknown>;

export function ProviderEvidence({ request }: { request: (path: string) => Promise<Record<string, unknown>> }) {
  const [date, setDate] = useState("");
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    setBusy(true); setError(""); setResult(null);
    try { setResult(await request("model/provider-fixtures?" + new URLSearchParams({date}))); }
    catch (e) { setError(e instanceof Error ? e.message : "Provider unavailable"); }
    finally { setBusy(false); }
  }
  const records = (result?.records || []) as Row[];
  return <section className="rounded-xl border border-slate-200 bg-white p-5">
    <h2 className="font-semibold">Provider fixture evidence</h2>
    <p className="my-2 text-sm text-slate-600">SportScore documented public fixture feed. Venue, squads, playing XI, toss and scorecards remain unavailable unless supplied by an authorized source.</p>
    <div className="flex flex-wrap items-end gap-3">
      <label>Fixture date<input className="ml-2 rounded border border-slate-300 p-2" type="date" value={date} onChange={e => setDate(e.target.value)}/></label>
      <button className="rounded-lg bg-[#216448] px-4 py-2 font-semibold text-white disabled:opacity-40" disabled={busy || !date} onClick={() => void load()}>Retrieve provider fixtures</button>
    </div>
    {result && <p className="mt-3 text-sm text-emerald-700">{String(result.attribution)} · {String(result.count)} returned</p>}
    {error && <p role="alert" className="mt-3 text-rose-700">{error}</p>}
    {records.length > 0 && <div className="mt-3 overflow-auto"><table className="w-full text-left text-xs"><thead><tr>{["competition","home_team","away_team","status","start_time_utc","playing_xi","toss"].map(key => <th className="p-2" key={key}>{key.replaceAll("_", " ")}</th>)}</tr></thead><tbody>{records.map((row, index) => <tr className="border-t" key={index}>{["competition","home_team","away_team","status","start_time_utc","playing_xi","toss"].map(key => <td className="p-2" key={key}>{row[key] == null ? "Unavailable" : String(row[key])}</td>)}</tr>)}</tbody></table></div>}
  </section>;
}
