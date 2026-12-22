import { useMemo, useState } from "react";
import type { ApiRequest, Json } from "./types";
import { discoveryMatches, type ResearchFixture } from "../providerContract";
import { sourceReportedFixture } from "../components/xiEvidence";
import { Notice, PageHead, Status } from "./Shell";

function teamsFromDetail(detail: Json): Array<{ team: string; players: any[] }> {
  const value = detail.playing_xi;
  if (!value || typeof value !== "object") return [];
  if (Array.isArray(value.teamPlayers)) return value.teamPlayers.filter((team: Json) => team.type === "PLAYING").map((team: Json) => ({
    team: team.team.longName || team.team.name,
    players: (team.players || []).map((entry: Json) => ({ id: String(entry.player.id), name: entry.player.longName || entry.player.name, canonical_id: null, role: null })),
  }));
  return Object.entries(value).filter(([, players]) => Array.isArray(players)).map(([team, entries]) => ({ team, players: (entries as any[]).map(p => ({ id: String(p.id), name: p.name || p.longName, canonical_id: p.canonical_id || null, role: p.role || null })) }));
}

export function Fixtures({ request, catalog, loading, error, refresh, onPrepared }: { request: ApiRequest; catalog: Json | null; loading: boolean; error: string; refresh: () => Promise<void>; onPrepared: (fixture: Json) => void }) {
  const [filter, setFilter] = useState("");
  const [selected, setSelected] = useState<ResearchFixture | null>(null);
  const [detail, setDetail] = useState<Json | null>(null);
  const [review, setReview] = useState<Json | null>(null);
  const [attested, setAttested] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const fixtures = useMemo(() => {
    try {
      const normalized = Array.isArray(catalog?.matches)
        ? { matches: catalog.matches.map((item: Json) => ({ ...item, id: item.id || item.match_id, provider_id: item.provider_id || item.id || item.match_id, provider: item.provider || "local", teams: item.teams || [item.home_team, item.away_team].filter(Boolean), competition: item.competition || item.event_name, event_name: item.event_name || item.competition })) }
        : {};
      return discoveryMatches(normalized).filter(item => `${item.teams.join(" ")} ${item.event_name}`.toLowerCase().includes(filter.toLowerCase()));
    } catch { return []; }
  }, [catalog, filter]);
  const teams = detail ? teamsFromDetail(detail) : [];
  const health = catalog?.sources || {};

  async function select(item: ResearchFixture) {
    setSelected(item); setDetail(null); setReview(null); setAttested(false); setMessage(""); setBusy(true);
    try {
      const result = await request(`model/fixtures?${new URLSearchParams({ provider: item.provider, provider_id: item.provider_id })}`);
      setDetail(result);
      const xi = teamsFromDetail(result);
      const toss = result.toss || {};
      const prepared = sourceReportedFixture({
        matchId: item.fixture_id, matchDate: item.match_date, gender: result.gender || item.gender || "", format: result.format || item.format || "",
        venue: item.venue || undefined, source: result.source_url || item.match.source_url || item.match.source || "provider",
        tossWinner: toss.winner || toss.winner_team, tossDecision: toss.decision,
        fresh: !item.match.stale && item.match.detail_status === "SOURCE_RETRIEVED" && result.status === "SOURCE_RETRIEVED",
        teams: xi.map(team => ({ team: team.team, players: team.players.map(p => ({ id: p.canonical_id, name: p.name, role: p.role })) })),
      });
      setReview(prepared.fixture ? prepared : null);
    } catch (e) { setMessage(e instanceof Error ? e.message : "Unable to retrieve fixture detail"); }
    finally { setBusy(false); }
  }

  return <>
    <PageHead eyebrow="Actual source observations" title="Fixture workspace" description="Select a real provider fixture. Review freshness, source-reported XIs and identity evidence before using any match scenario." actions={<button className="btn" disabled={loading} onClick={() => void refresh()}>Refresh catalog</button>} />
    {error && <Notice tone="error">{error}</Notice>}
    {catalog?.partial_outage && <Notice tone="amber">Some provider sources are degraded. Healthy observations remain available; stale records are explicitly marked.</Notice>}
    <div className="grid split" style={{ marginTop: 18 }}>
      <section className="panel">
        <div className="panel-head"><div><h2>Observed fixtures</h2><p>{fixtures.length} matching records · latest retrieved catalog</p></div><Status tone={catalog?.stale ? "warn" : ""}>{catalog?.stale ? "Stale" : "Current"}</Status></div>
        <div className="field" style={{ marginBottom: 14 }}><label htmlFor="fixture-search">Filter by team or competition</label><input id="fixture-search" value={filter} onChange={e => setFilter(e.target.value)} placeholder="Search observed fixtures" /></div>
        <div className="fixture-list">{loading ? <div className="empty"><span className="spinner" />Retrieving actual provider observations…</div> : fixtures.length ? fixtures.map(item => <button key={item.fixture_id} className={`fixture-item ${selected?.fixture_id === item.fixture_id ? "selected" : ""}`} onClick={() => void select(item)}><div className="fixture-title">{item.teams.join(" vs ")}</div><div className="fixture-meta">{item.event_name || "Competition unavailable"} · {item.format || "Format unavailable"}<br />{item.start_utc || item.match_date || "Schedule unavailable"}</div><div className="fixture-foot"><span className="provider">{item.provider}:{item.provider_id}</span><Status tone={item.match.stale ? "warn" : ""}>{item.status || "Observed"}</Status></div></button>) : <div className="empty">No observed fixture matches this filter.<br />Refresh the source catalog or adjust the search.</div>}</div>
        <div className="divider" /><div className="tag-list">{Object.entries(health).map(([name, value]: [string, any]) => <Status key={name} tone={value.status === "OK" ? "" : "warn"}>{name}: {value.status}</Status>)}</div>
      </section>
      <section className="panel">
        <div className="panel-head"><div><h2>Evidence review</h2><p>Provider data is not automatically confirmed.</p></div>{selected && <Status>{selected.provider}</Status>}</div>
        {!selected ? <div className="empty">Choose a fixture to inspect its source-reported XI, toss and identity evidence.</div> : busy ? <div className="empty"><span className="spinner" />Loading fixture detail…</div> : <>
          <h3>{selected.teams.join(" vs ")}</h3><p className="fine">{selected.event_name} · {selected.venue || "Venue unavailable"}</p>
          {message && <Notice tone="error">{message}</Notice>}
          {detail && <><div className="notice neutral">Toss: <strong>{detail.toss?.winner || detail.toss?.winner_team || "Not reported"} · {detail.toss?.decision || "not reported"}</strong><br /><span className="fine">Detail status: {detail.status || "Unavailable"}</span></div>
            <div style={{ marginTop: 16 }}>{teams.length ? teams.map(team => <div key={team.team} style={{ marginBottom: 16 }}><h3>{team.team} <span className="fine">· provider-reported XI</span></h3><div className="table-wrap"><table className="data-table"><thead><tr><th>Player</th><th>Identity / role</th></tr></thead><tbody>{team.players.map((player, index) => <tr key={`${player.id}-${index}`}><td>{player.name}</td><td className="fine">{player.canonical_id ? `Canonical: ${player.canonical_id}` : "Canonical ID unresolved"}<br />{player.role || "Role unresolved"}</td></tr>)}</tbody></table></div></div>) : <Notice tone="amber">A complete provider-reported playing XI is not available yet. This fixture cannot be used as a confirmed XI.</Notice>}</div>
          </>}
          {review?.readyForReview && review.fixture && <div className="stack" style={{ marginTop: 16 }}><Notice tone="amber">Structural XI, identity, toss and freshness checks passed. Review the source evidence before attesting it.</Notice><label className="check-row"><input type="checkbox" checked={attested} onChange={e => setAttested(e.target.checked)} />I confirm this XI and toss using the supplied source evidence.</label><button className="btn primary" disabled={!attested} onClick={() => onPrepared(review.fixture)}>Continue to analysis</button></div>}
          {detail && !review && teams.length > 0 && <Notice>Review is not ready: identities, roles, toss or current evidence are unresolved.</Notice>}
        </>}
      </section>
    </div>
  </>;
}
