import type { Readiness, View, Json } from "./types";
import { Notice, PageHead, Status } from "./Shell";

export function Overview({ readiness, catalog, onNavigate }: { readiness: Readiness | null; catalog: Json | null; onNavigate: (view: View) => void }) {
  const matches = Array.isArray(catalog?.matches) ? catalog.matches.length : 0;
  const quality = catalog?.quality_report || {};
  return <>
    <PageHead eyebrow="Cricket intelligence, with receipts" title="Make every team decision explainable." description="A focused workspace for match evidence, scenario analysis and legal fantasy lineups. Built to show what is known, what is modeled and what still needs confirmation." actions={<button className="btn primary" onClick={() => onNavigate("fixtures")}>Open match workspace</button>} />
    <div className="grid four" style={{ marginBottom: 18 }}>
      <div className="panel"><div className="metric-label">Runtime</div><div className="metric-value">{readiness?.status === "GRAND_LEAGUE_ENGINE_READY" ? "Ready" : "Review"}</div><div className="metric-note">Application availability, not predictive certification.</div></div>
      <div className="panel"><div className="metric-label">Model cohorts</div><div className="metric-value">{readiness?.modelArtifactsAvailable ?? "—"} / 4</div><div className="metric-note">Artifact availability checked from the service.</div></div>
      <div className="panel"><div className="metric-label">Specialist worker</div><div className="metric-value">{readiness?.workerOnline === true ? "Online" : readiness?.workerOnline === false ? "Offline" : "—"}</div><div className="metric-note">{readiness?.specialistCohorts ?? "—"} / 4 verified bundles · IAM-authenticated inference</div></div>
      <div className="panel"><div className="metric-label">Fixture observations</div><div className="metric-value">{matches || "—"}</div><div className="metric-note">Provider observations, not confirmed playing XIs.</div></div>
      <div className="panel"><div className="metric-label">Identity mappings</div><div className="metric-value">{quality.exact_provider_identity_mappings ?? "—"}</div><div className="metric-note">Exact registry links in the latest retrieved catalog.</div></div>
    </div>
    <div className="grid split">
      <section className="panel">
        <div className="panel-head"><div><h2>From fixture to defensible team</h2><p>A deliberate evidence path, not a black-box pick list.</p></div></div>
        <div className="timeline">
          {[ ["01", "Choose actual match evidence", "Browse source-reported fixtures, freshness and provider health. Probable squads remain unconfirmed."], ["02", "Review identities and toss", "Resolve canonical player identities and roles. Explicitly attest the XI and batting-first side yourself."], ["03", "Run scenario analysis", "Generate joint player distributions with saved model provenance and ledger-audited innings."], ["04", "Build a legal lineup", "Apply actual contest credits, roles and side constraints. Compare ceiling and leverage without promising a rank."] ].map(([n, title, body]) => <div className="timeline-step" key={n}><span className="step-number">{n}</span><div><h3>{title}</h3><p>{body}</p></div></div>)}
        </div>
      </section>
      <div className="stack">
        <section className="panel"><div className="panel-head"><h2>Evidence boundary</h2><Status tone="warn">Uncalibrated</Status></div><p className="fine">Model availability and contest-rank accuracy are different things. The service currently makes no full-fantasy or actual contest-rank calibration claim.</p><div className="divider" /><div className="stack small"><div><span className="fine">Production model qualified</span><div><Status>{readiness?.qualified ? "Yes" : "No"}</Status></div></div><div><span className="fine">Full fantasy calibrated</span><div><Status>{readiness?.fantasyCalibrated ? "Yes" : "No"}</Status></div></div><div><span className="fine">Actual rank calibration</span><div><Status>{readiness?.rankCalibrated ? "Yes" : "No"}</Status></div></div></div></section>
        <Notice tone="amber">Source-reported XI is not your confirmed XI. Human attestation is required before final match analysis.</Notice>
        <section className="panel"><h3>Workspace principles</h3><ul className="fine"><li>Observed facts stay separate from modeled estimates.</li><li>Role, credit and side constraints are enforced.</li><li>Cold starts and missing evidence stay visible.</li><li>No automatic contest entry or payment action.</li></ul></section>
      </div>
    </div>
  </>;
}
