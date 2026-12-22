import { useMemo, useState } from "react";

type Row = Record<string, unknown>;
type Props = {
  feed: Row;
  error: string;
  busy: boolean;
  onOpen: (match: Row) => void;
};

const text = (value: unknown): string =>
  value === null || value === undefined || value === "" ? "Unavailable" : String(value);
const object = (value: unknown): Row =>
  value && typeof value === "object" && !Array.isArray(value) ? (value as Row) : {};
const list = (value: unknown): Row[] =>
  Array.isArray(value) ? value.filter((x) => x && typeof x === "object" && !Array.isArray(x)) as Row[] : [];

function Score({ match }: { match: Row }) {
  const scores = object(match.scores);
  const teams = Array.isArray(match.teams) ? match.teams.map(String) : [];
  if (!Object.keys(scores).length) return <span className="desk-muted">{text(match.status_text)}</span>;
  return <>{teams.map((team, index) => {
    const score = object(scores[String(index)]);
    return <span key={team} className="match-score-line"><strong>{team}</strong> {text(score.score)} <small>{text(score.score_info)}</small></span>;
  })}</>;
}

export function MatchCentre({ feed, error, busy, onOpen }: Props) {
  const [section, setSection] = useState("upcoming");
  const [query, setQuery] = useState("");
  const matches = useMemo(() => list(feed.matches), [feed]);
  const filtered = useMemo(() => matches.filter((match) => {
    const status = String(match.status || "UNKNOWN");
    if (section !== "all" && section !== "search" && status !== section.toUpperCase()) return false;
    if (section === "archive") return false;
    const haystack = JSON.stringify(match).toLowerCase();
    return !query || haystack.includes(query.toLowerCase());
  }), [matches, section, query]);
  const sources = Object.entries(object(feed.sources));
  const archive = matches.filter((match) => String(match.status) === "COMPLETED");
  const displayed = section === "archive" ? archive.filter((match) => !query || JSON.stringify(match).toLowerCase().includes(query.toLowerCase())) : filtered;
  return <div className="space-y-5">
    <div className="desk-toolbar">
      <div><h3 className="text-lg font-bold">Match Centre</h3><p className="desk-muted">Source-backed fixtures and independent workspaces · snapshot {text(feed.observed_at)}</p></div>
      <span className={feed.stale || feed.partial_outage ? "text-amber-300" : "text-emerald-300"}>{feed.stale ? "Source health degraded" : feed.partial_outage ? "Partial source coverage" : "Current source snapshot"}</span>
    </div>
    {error && <p role="alert" className="text-amber-300">{error}</p>}
    <div className="match-source-grid">
      {sources.map(([provider, value]) => {
        const health = object(value);
        return <div key={provider} className="match-source">
          <strong>{provider}</strong>
          <span className={health.status === "OK" ? "text-emerald-300" : "text-amber-300"}>{text(health.status)}</span>
          <small>{text(health.count)} fixtures · {text(health.latency_ms)} ms</small>
          <small title={text(health.error)}>{text(health.error_type)}</small>
        </div>;
      })}
    </div>
    <div className="desk-toolbar">
      <div className="match-section-tabs" role="tablist">
        {[["upcoming", "Upcoming"], ["live", "Live"], ["completed", "Completed"], ["archive", "Historical archive"], ["all", "All matches"]].map(([id, label]) =>
          <button key={id} role="tab" aria-selected={section === id} className={section === id ? "active" : ""} onClick={() => setSection(id)}>{label}</button>)}
      </div>
      <input aria-label="Search matches" className="match-search" placeholder="Search team, competition, venue or format" value={query} onChange={(event) => { setQuery(event.target.value); if (event.target.value) setSection("all"); }} />
    </div>
    {section === "archive" && <p className="desk-muted">Completed source records. No future-dated evidence is used for pre-match research.</p>}
    {!displayed.length && <p className="desk-muted">No source fixtures in this section. No substitute fixtures are generated.</p>}
    <div className="match-list">
      {displayed.map((match) => <article key={String(match.id)} className="match-card">
        <div className="match-card-top">
          <span className="match-status">{text(match.status)}</span>
          <span className="desk-muted">{text(match.provider)} · {text(match.detail_observed_at || feed.observed_at)}</span>
        </div>
        <h4>{Array.isArray(match.teams) ? match.teams.join(" vs ") : text(match.id)}</h4>
        <p className="match-competition">{text(match.competition)}</p>
        <div className="match-facts">
          <span>{text(match.format || match.provider_format)}</span>
          <span>{text(match.start_utc)}</span>
          <span>{text(match.venue)}</span>
          <span>{text(match.scope)}</span>
        </div>
        <div className="match-score"><Score match={match} /></div>
        {!!object(match.toss).winner && <p className="match-toss">Toss: {text(object(match.toss).winner)} elected to {text(object(match.toss).decision)}</p>}
        {!!match.playing_xi && <p className="match-xi">Announced playing XI available for both sides.</p>}
        <div className="match-card-bottom">
          <span className="desk-muted">{text(match.verification)}</span>
          <button className="desk-primary" disabled={busy} onClick={() => onOpen(match)}>Open independent workspace</button>
        </div>
      </article>)}
    </div>
    {!!list(feed.quarantine).length && <p className="text-amber-300">{list(feed.quarantine).length} ambiguous cross-provider records quarantined; not merged.</p>}
  </div>;
}
