import { useState } from "react";

export function BblResearch({ request }: { request: (path: string, body?: unknown) => Promise<any> }) {
  const [data, setData] = useState<any>(null);
  const [venue, setVenue] = useState<any>(null);
  const [player, setPlayer] = useState<any>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [matchId, setMatchId] = useState("");
  const [analysis, setAnalysis] = useState<any>(null);
  const [playerId, setPlayerId] = useState("");
  async function call(task: () => Promise<void>) {
    setBusy(true); setError("");
    try { await task(); } catch (e) { setError(e instanceof Error ? e.message : "BBL evidence unavailable"); }
    finally { setBusy(false); }
  }
  const load = () => call(async () => { setData(await request("model/bbl")); setVenue(null); setPlayer(null); });
  const showVenue = (name: string) => call(async () => setVenue(await request("model/bbl?" + new URLSearchParams({venue: name}))));
  const showPlayer = () => call(async () => {
    if (!playerId.trim()) throw new Error("Canonical player ID required");
    setPlayer(await request("model/bbl?" + new URLSearchParams({player_id: playerId.trim()})));
  });
  const analyze = () => setAnalysis({status: "PRE_TOSS_RESEARCH", matchId: matchId.trim(), message: "Prediction is blocked until canonical provider IDs, a compatible pre-cutoff model, and independently verified XI/toss are available."});
  return <section className="mb-4 rounded-xl border border-slate-200 bg-white p-5" data-testid="bbl-research">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><h2 className="font-semibold">Men's BBL historical intelligence</h2><p className="text-sm text-slate-500">Cricsheet observed evidence · RESEARCH ONLY · no WBBL ingestion</p></div>
      <button className="rounded-lg bg-[#216448] px-4 py-2 font-semibold text-white disabled:opacity-40" disabled={busy} onClick={() => void load()}>Load BBL evidence</button>
    </div>
    {data && <div className="mt-3 space-y-3">
      <p className="text-sm"><strong>{data.counts.matches}</strong> matches · <strong>{data.counts.all_deliveries.toLocaleString()}</strong> deliveries · <strong>{data.counts.players}</strong> players · <strong>{data.counts.venues}</strong> venues</p>
      <p className="text-xs text-slate-600">{Object.keys(data.seasons).join(" · ")}</p>
      <div className="max-h-64 overflow-auto rounded-lg border border-slate-200"><table className="w-full text-left text-xs"><thead className="bg-slate-50"><tr><th className="p-2">Venue</th><th className="p-2">Matches</th><th className="p-2">1st innings avg</th><th className="p-2">Chase win %</th></tr></thead><tbody>{data.venues.map((row: any) => <tr key={row.venue} className="border-t"><td className="p-2"><button className="text-emerald-800 underline" onClick={() => void showVenue(row.venue)}>{row.venue}</button></td><td className="p-2">{row.matches}</td><td className="p-2">{row.first_innings.mean?.toFixed(1)}</td><td className="p-2">{row.chasing_win_percentage?.toFixed(1)}</td></tr>)}</tbody></table></div>
      <div className="flex gap-2"><input aria-label="BBL canonical player ID" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" value={playerId} onChange={e => setPlayerId(e.target.value)} placeholder="Canonical player ID"/><button className="rounded-lg bg-[#216448] px-3 py-2 text-sm text-white" disabled={busy} onClick={() => void showPlayer()}>Player history</button></div>
    </div>}
    {venue && <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm"><h3 className="font-semibold">{venue.venue}</h3><p>{venue.record.matches} matches · {venue.record.season_range.join("–")}</p><p>First innings: mean {venue.record.first_innings.mean?.toFixed(1)}, median {venue.record.first_innings.median}; second innings: mean {venue.record.second_innings.mean?.toFixed(1)}, median {venue.record.second_innings.median}.</p><p>Pitch: {venue.record.pitch_condition} · boundaries: {venue.record.boundary_dimensions} · weather: {venue.record.weather}</p><p className="text-xs text-slate-600">Source: {venue.source.archive}</p></div>}
    <div className="mt-3 rounded-lg border border-emerald-200 p-3 text-sm"><label className="block text-xs font-semibold">Historical BBL match ID<input aria-label="Historical BBL match ID" className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" value={matchId} onChange={e => setMatchId(e.target.value)} placeholder="e.g. 1324624"/></label><button className="mt-2 rounded-lg bg-[#216448] px-3 py-2 text-white" disabled={busy} onClick={() => void analyze()}>Check prediction evidence</button>{analysis && <div className="mt-2"><p><strong>Analysis ID:</strong> <code>{analysis.storage?.record_id}</code></p><p>{analysis.message || "Analysis is research-only; model and XI chronology must be verified."}</p></div>}</div>
    {player && <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm"><h3 className="font-semibold">{player.player.identity?.unique_name || player.player_id}</h3><p>{player.player.matches} source-listed appearances · {player.player.batting.runs} runs · SR {player.player.batting.strike_rate?.toFixed(1)} · {player.player.bowling.wickets} wickets · economy {player.player.bowling.economy?.toFixed(2)}</p><p className="text-xs text-slate-600">Observed historical aggregates, not independently certified forecasts. Source-listed squads are not confirmed XI.</p></div>}
    {error && <p role="alert" className="mt-3 rounded-lg border border-rose-700 p-3 text-sm text-rose-700">{error}</p>}
  </section>;
}
