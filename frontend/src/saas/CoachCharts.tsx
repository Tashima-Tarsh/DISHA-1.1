import { motion } from "motion/react";
import type { Json } from "./types";

function num(v: unknown, fallback = 0): number {
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
}

export function CeilingRangeChart({ players }: { players: Json[] }) {
  if (!players.length) return null;
  const sorted = [...players]
    .sort((a, b) => num(b.quantiles?.[2], num(b.mean)) - num(a.quantiles?.[2], num(a.mean)))
    .slice(0, 12);
  const maxVal = Math.max(1, ...sorted.map(p => num(p.quantiles?.[2], num(p.mean))));

  return (
    <div className="coach-chart">
      <div className="panel-head">
        <div>
          <h3>Simulated Fantasy Ceiling (P10 · Median · P90)</h3>
          <p>Top 12 players by 90th-percentile scenario upside</p>
        </div>
      </div>
      <div className="range-list">
        {sorted.map((p, idx) => {
          const p10 = num(p.quantiles?.[0]);
          const p50 = num(p.quantiles?.[1], num(p.mean));
          const p90 = num(p.quantiles?.[2], num(p.mean));
          const leftPct = Math.max(0, Math.min(100, (p10 / maxVal) * 100));
          const widthPct = Math.max(2, Math.min(100 - leftPct, ((p90 - p10) / maxVal) * 100));
          const medPct = Math.max(0, Math.min(100, (p50 / maxVal) * 100));
          return (
            <div className="range-row" key={String(p.id || p.name || idx)}>
              <div className="range-name" title={String(p.name)}>
                <span className="mono range-rank">{String(idx + 1).padStart(2, "0")}</span>
                <span>{String(p.name || p.id)}</span>
              </div>
              <div className="range-track" aria-label={`${p.name}: P10 ${p10.toFixed(1)}, Median ${p50.toFixed(1)}, P90 ${p90.toFixed(1)}`}>
                <motion.div
                  className="range-span"
                  initial={{ width: 0, opacity: 0.4 }}
                  animate={{ width: `${widthPct}%`, opacity: 1 }}
                  transition={{ duration: 0.45, delay: idx * 0.03 }}
                  style={{ left: `${leftPct}%` }}
                />
                <span className="range-median" style={{ left: `${medPct}%` }} title={`Median ${p50.toFixed(1)}`} />
              </div>
              <div className="mono range-vals">
                {p10.toFixed(0)} · <strong>{p50.toFixed(0)}</strong> · {p90.toFixed(0)}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function EnsembleBreakdown({ ensemble }: { ensemble: Json | null | undefined }) {
  if (!ensemble || !ensemble.applied_weights) return null;
  const entries = Object.entries(ensemble.applied_weights as Record<string, unknown>);
  if (!entries.length) return null;
  return (
    <div className="coach-chart mt-md">
      <div className="panel-head">
        <div>
          <h3>Model Fusion Weights</h3>
          <p>Selected: {String(ensemble.selected_model || "Fusion")}</p>
        </div>
      </div>
      <div className="stack small">
        {entries.map(([name, weight], idx) => {
          const pct = Math.max(0, Math.min(100, num(weight) * 100));
          return (
            <div className="weight-row" key={name}>
              <span className="mono weight-label">{name}</span>
              <div className="weight-track">
                <motion.div
                  className="weight-fill"
                  initial={{ width: 0 }}
                  animate={{ width: `${pct}%` }}
                  transition={{ duration: 0.5, delay: idx * 0.05 }}
                />
              </div>
              <span className="mono weight-val">{pct.toFixed(1)}%</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function LeverageChart({ hiddenGems }: { hiddenGems: Json | null | undefined }) {
  if (!hiddenGems) return null;
  const gems = Array.isArray(hiddenGems.top_hidden_gems) ? hiddenGems.top_hidden_gems : [];
  const traps = Array.isArray(hiddenGems.top_overselected_traps) ? hiddenGems.top_overselected_traps : [];
  const items: Json[] = [
    ...gems.map((g: Json) => ({ ...g, kind: "gem" })),
    ...traps.map((t: Json) => ({ ...t, kind: "trap" })),
  ];
  if (!items.length) return null;
  const maxAbs = Math.max(10, ...items.map(i => Math.abs(num(i.score_leverage_percentage_points))));

  return (
    <div className="coach-chart mt-md">
      <div className="panel-head">
        <div>
          <h3>Hidden Gems vs Overselected Traps</h3>
          <p>Simulated Top-XI Share minus Public Ownership (percentage points)</p>
        </div>
      </div>
      <div className="range-list">
        {items.map((item: Json, idx: number) => {
          const lev = num(item.score_leverage_percentage_points);
          const pct = Math.min(100, (Math.abs(lev) / maxAbs) * 100);
          const isGem = lev >= 0;
          return (
            <div className="range-row" key={`${item.id}-${idx}`}>
              <div className="range-name">
                <span className={`status ${isGem ? "" : "error"}`}>{isGem ? "GEM" : "TRAP"}</span>
                <span>{String(item.name || item.id)}</span>
              </div>
              <div className="weight-track">
                <motion.div
                  className={isGem ? "weight-fill" : "weight-fill trap"}
                  initial={{ width: 0 }}
                  animate={{ width: `${pct}%` }}
                  transition={{ duration: 0.45, delay: idx * 0.04 }}
                />
              </div>
              <div className="mono range-vals">
                {lev >= 0 ? "+" : ""}{lev.toFixed(1)}pp ({num(item.ownership).toFixed(0)}% own)
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function CoachReasonCards({ players, result }: { players?: Json[]; result?: Json | null }) {
  const cards: Array<{ tag: string; title: string; reason: string; tone?: "warn" | "error" | "" }> = [];

  if (Array.isArray(players) && players.length) {
    const byP90 = [...players].sort((a, b) => num(b.quantiles?.[2], num(b.mean)) - num(a.quantiles?.[2], num(a.mean)));
    const top = byP90[0];
    if (top) {
      const p10 = num(top.quantiles?.[0]);
      const p50 = num(top.quantiles?.[1], num(top.mean));
      const p90 = num(top.quantiles?.[2], num(top.mean));
      cards.push({
        tag: "Ceiling Anchor",
        title: String(top.name || top.id),
        reason: `Leads the match pool in 90th-percentile upside (${p90.toFixed(1)} pts) with a ${p50.toFixed(1)} median and ${p10.toFixed(1)} floor.`,
      });
    }
    const safest = [...players].sort((a, b) => num(b.quantiles?.[0]) - num(a.quantiles?.[0]))[0];
    if (safest && safest.id !== top?.id) {
      cards.push({
        tag: "High-Floor Core",
        title: String(safest.name || safest.id),
        reason: `Highest 10th-percentile floor (${num(safest.quantiles?.[0]).toFixed(1)} pts), providing stability when variance hits.`,
      });
    }
  }

  const gems = result?.hidden_gems?.top_hidden_gems;
  if (Array.isArray(gems) && gems.length) {
    const g = gems[0];
    const archetypes = Array.isArray(g.gem_types) ? g.gem_types.map((t: Json) => t.label).join(", ") : "";
    cards.push({
      tag: "Hidden Gem",
      title: String(g.name || g.id),
      reason: `+${num(g.score_leverage_percentage_points).toFixed(1)}pp scenario leverage at ${num(g.ownership).toFixed(1)}% ownership${archetypes ? ` (${archetypes})` : ""}.`,
    });
  }

  const traps = result?.hidden_gems?.top_overselected_traps;
  if (Array.isArray(traps) && traps.length) {
    const t = traps[0];
    cards.push({
      tag: "Trap Alert",
      title: String(t.name || t.id),
      reason: `Owned by ${num(t.ownership).toFixed(1)}% of the field but ${num(t.score_leverage_percentage_points).toFixed(1)}pp below winning-XI frequency.`,
      tone: "error",
    });
  }

  const cap = result?.players?.find((p: Json) => p.captain);
  const vc = result?.players?.find((p: Json) => p.vice_captain);
  if (cap || vc) {
    cards.push({
      tag: "Multiplier Strategy",
      title: `${cap?.name || result?.captain || "Captain"} (2x) · ${vc?.name || result?.vice_captain || "VC"} (1.5x)`,
      reason: `Selected under ${String(result?.objective || "joint ceiling")} objective across audited scenario draws while respecting credit & role caps.`,
    });
  }

  if (!cards.length) return null;

  return (
    <div className="coach-grid mt-md">
      {cards.map((c, idx) => (
        <motion.div
          key={c.tag + c.title}
          className="coach-card"
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: idx * 0.06 }}
        >
          <div className="coach-card-head">
            <span className={`status ${c.tone || ""}`}>{c.tag}</span>
          </div>
          <h4>{c.title}</h4>
          <p className="fine">{c.reason}</p>
        </motion.div>
      ))}
    </div>
  );
}


export function EliminationLedgerCard({ elimination }: { elimination: Json | null | undefined }) {
  const ledger = Array.isArray(elimination?.ledger) ? elimination.ledger : [];
  const swaps = Array.isArray(elimination?.swap_audits) ? elimination.swap_audits : [];
  if (!ledger.length) return null;
  const topIn = ledger.filter((r: Json) => String(r.status).startsWith("IN")).slice(0, 6);
  const topFade = ledger.filter((r: Json) => r.status === "FADED (OUT)").slice(0, 4);

  return (
    <div className="coach-chart mt-md">
      <div className="panel-head">
        <div>
          <h3>Elimination & Unique-Contribution Ledger</h3>
          <p>Who you knock out by fading vs unique separation added by each pick</p>
        </div>
      </div>
      {swaps.length > 0 && (
        <div className="coach-grid mb-sm">
          {swaps.map((s: Json, i: number) => (
            <div className="coach-card" key={`${s.fade_id}-${s.trump_id}-${i}`}>
              <span className={`status ${Number(s.net_elimination_edge) > 0 ? "" : "warn"}`}>
                Swap Edge {Number(s.net_elimination_edge) >= 0 ? "+" : ""}{Number(s.net_elimination_edge).toFixed(1)}
              </span>
              <h4>Fade {String(s.fade_id)} → {String(s.trump_id)}</h4>
              <p className="fine">Knocks out ~{Number(s.eliminated_field_share).toFixed(1)}% of field if fade busts.</p>
            </div>
          ))}
        </div>
      )}
      <div className="table-wrap">
        <table className="data-table">
          <thead><tr><th>Player</th><th>Status</th><th>Own %</th><th>Field Elim %</th><th>UCS / FES</th></tr></thead>
          <tbody>
            {[...topIn, ...topFade].map((row: Json) => (
              <tr key={String(row.pid)}>
                <td>{String(row.name)}</td>
                <td><span className={`status ${row.status === "FADED (OUT)" ? "error" : ""}`}>{String(row.status)}</span></td>
                <td>{Number(row.own_pct).toFixed(1)}%</td>
                <td>{Number(row.field_eliminated_if_boom_pct).toFixed(1)}%</td>
                <td>{Number(row.score).toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
