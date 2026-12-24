import type { ReactNode } from "react";
import type { Readiness, View } from "./types";
import { ErrorBoundary } from "./ErrorBoundary";
import { ClerkAuthControls } from "./ClerkGate";

const views: Array<[View, string, string]> = [
  ["overview", "01", "Overview"], ["fixtures", "02", "Fixtures"],
  ["analysis", "03", "Analysis"], ["lineups", "04", "Lineups"], ["evidence", "05", "Evidence"],
];

export function Shell({ view, onNavigate, readiness, children }: { view: View; onNavigate: (view: View) => void; readiness: Readiness | null; children: ReactNode }) {
  const available = readiness?.modelArtifactsAvailable === 4;
  return <><a className="skip-link" href="#main-content">Skip to main content</a><div className="saas-shell">
    <aside className="saas-sidebar">
      <div className="brand"><span className="brand-mark">D</span><div><div className="brand-name">DISHA</div><span className="brand-sub">CRICKET INTELLIGENCE</span></div></div>
      <div className="nav-label">Workspace</div>
      <nav className="saas-nav" aria-label="Workspace navigation">
        {views.map(([id, number, label]) => <button type="button" aria-label={`Go to ${label}`} key={id} className={`nav-button ${view === id ? "active" : ""}`} aria-current={view === id ? "page" : undefined} onClick={() => onNavigate(id)}><span className="nav-number" aria-hidden="true">{number}</span><span className="nav-text">{label}</span></button>)}
      </nav>
      <div className="sidebar-bottom"><strong>Operational intelligence.</strong>Evidence-led match preparation and scenario-based team analysis. No automatic contest entry.</div>
    </aside>
    <div className="saas-main">
      <header className="topbar">
        <span className="breadcrumb">DISHA / Cricket operations / <strong>{views.find(([id]) => id === view)?.[2]}</strong></span>
        <div className="topbar-actions">
          <span className="research-badge"><i className={`dot ${available ? "" : "amber"}`} />{readiness ? `${available ? "Engine operational" : "Service attention"} · evidence-led` : "Checking service…"}</span>
          <ClerkAuthControls />
        </div>
      </header>
      <main className="page" id="main-content"><ErrorBoundary key={view}>{children}</ErrorBoundary></main>
    </div>
  </div></>;
}

export function PageHead({ eyebrow, title, description, actions }: { eyebrow: string; title: string; description: string; actions?: ReactNode }) {
  return <div className="page-head"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{actions && <div className="head-actions">{actions}</div>}</div>;
}

export function Notice({ tone = "", children }: { tone?: "amber" | "error" | "neutral" | ""; children: ReactNode }) {
  return <div className={`notice ${tone}`} role={tone === "error" ? "alert" : "status"} aria-live={tone === "error" ? "assertive" : "polite"}>{children}</div>;
}

export function Status({ children, tone = "" }: { children: ReactNode; tone?: "warn" | "off" | "error" | "" }) {
  return <span className={`status ${tone}`}>{children}</span>;
}
