import { Suspense, lazy, useState } from "react";
import { motion } from "motion/react";
import type { Readiness, View, Json } from "./types";
import type { CameraPreset } from "../types";
import { Notice, PageHead, Status } from "./Shell";
import { CoachGreeting } from "./ClerkGate";

const StadiumWebGL = lazy(() => import("../components/StadiumWebGL").then(m => ({ default: m.StadiumWebGL })));

const CAMERA_MODES: Array<[CameraPreset, string]> = [
  ["broadcast", "Broadcast"],
  ["stadium_orbit", "3D Orbit"],
  ["batter_view", "Batter"],
  ["bowler_view", "Bowler"],
  ["top_down", "Top Down"],
];

export function Overview({ readiness, catalog, onNavigate }: { readiness: Readiness | null; catalog: Json | null; onNavigate: (view: View) => void }) {
  const matches = Array.isArray(catalog?.matches) ? catalog.matches.length : 0;
  const quality = catalog?.quality_report || {};
  const [camera, setCamera] = useState<CameraPreset>("stadium_orbit");

  const metrics = [
    ["Runtime", readiness?.status === "GRAND_LEAGUE_ENGINE_READY" ? "Ready" : "Review", "Application availability, not predictive certification."],
    ["Model cohorts", `${readiness?.modelArtifactsAvailable ?? "—"} / 4`, "Artifact availability checked from the service."],
    ["Specialist worker", readiness?.workerOnline === true ? "Online" : readiness?.workerOnline === false ? "Offline" : "—", `${readiness?.specialistCohorts ?? "—"} / 4 verified bundles · IAM-authenticated inference`],
    ["Fixture observations", matches || "—", "Provider observations, not confirmed playing XIs."],
    ["Identity mappings", quality.exact_provider_identity_mappings ?? "—", "Exact registry links in the latest retrieved catalog."],
  ];

  return <>
    <PageHead eyebrow="Cricket intelligence, with receipts" title="Make every team decision explainable." description="A focused workspace for match evidence, scenario analysis and legal fantasy lineups. Built to show what is known, what is modeled and what still needs confirmation." actions={<button className="btn primary" onClick={() => onNavigate("fixtures")}>Open match workspace</button>} />
    <CoachGreeting />
    <div className="grid five mb-lg">
      {metrics.map(([label, val, note], idx) => (
        <motion.div
          key={String(label)}
          className="panel"
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: idx * 0.05 }}
        >
          <div className="metric-label">{label}</div>
          <div className="metric-value">{val}</div>
          <div className="metric-note">{note}</div>
        </motion.div>
      ))}
    </div>

    <section className="panel mb-lg">
      <div className="panel-head">
        <div>
          <h2>3D Matchday Pitch & Stadium</h2>
          <p>Interactive Three.js venue perspective for boundary dimensions, sightlines and tactical phases.</p>
        </div>
        <div className="head-actions">
          {CAMERA_MODES.map(([mode, label]) => (
            <button
              key={mode}
              type="button"
              className={`btn small ${camera === mode ? "primary" : ""}`}
              onClick={() => setCamera(mode)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="stadium-stage">
        <Suspense fallback={<div className="empty">Loading 3D stadium…</div>}>
          <StadiumWebGL key={camera} initialCamera={camera} venueName="DISHA Matchday Arena" />
        </Suspense>
      </div>
    </section>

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
