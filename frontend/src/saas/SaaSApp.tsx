import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { apiRequest } from "./api";
import { readinessFrom, type Json, type View } from "./types";
import { Shell } from "./Shell";
import { Overview } from "./Overview";
import { Fixtures } from "./Fixtures";
import { Analysis } from "./Analysis";
import { Lineups } from "./Lineups";
import { Evidence } from "./Evidence";
import "./design.css";

export function SaaSApp() {
  const [view, setView] = useState<View>(() => {
    const requested = window.location.hash.slice(1) as View;
    return ["overview", "fixtures", "analysis", "lineups", "evidence"].includes(requested) ? requested : "overview";
  });
  const [readiness, setReadiness] = useState<Json | null>(null);
  const [catalog, setCatalog] = useState<Json | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [prepared, setPrepared] = useState<Json | null>(null);
  const [analysis, setAnalysis] = useState<Json | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [service, fixtures] = await Promise.all([
        apiRequest("model/readiness?specialists=1"),
        apiRequest("model/fixtures"),
      ]);
      setReadiness(service); setCatalog(fixtures);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to reach the DISHA service"); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { let cancelled = false; queueMicrotask(() => { if (!cancelled) void refresh(); }); return () => { cancelled = true; }; }, [refresh]);
  useEffect(() => {
    const onHash = () => {
      const requested = window.location.hash.slice(1) as View;
      if (["overview", "fixtures", "analysis", "lineups", "evidence"].includes(requested)) setView(requested);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  function navigate(next: View) {
    setView(next); window.location.hash = next; window.scrollTo({ top: 0, behavior: "auto" });
  }

  return <Shell view={view} onNavigate={navigate} readiness={readiness ? readinessFrom(readiness) : null}>
    <AnimatePresence mode="wait">
      <motion.div
        key={view}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -6 }}
        transition={{ duration: 0.22 }}
      >
        {view === "overview" && <Overview readiness={readiness ? readinessFrom(readiness) : null} catalog={catalog} onNavigate={navigate} />}
        {view === "fixtures" && <Fixtures request={apiRequest} catalog={catalog} loading={loading} error={error} refresh={refresh} onPrepared={fixture => { setPrepared(fixture); navigate("analysis"); }} />}
        {view === "analysis" && <Analysis key={prepared?.match_id || "manual"} request={apiRequest} prepared={prepared} onAnalysis={setAnalysis} onContinue={() => navigate("lineups")} />}
        {view === "lineups" && <Lineups key={String(prepared?.match_id || analysis?.storage?.record_id || "manual")} request={apiRequest} analysis={analysis} prepared={prepared} />}
        {view === "evidence" && <Evidence request={apiRequest} readiness={readiness} analysis={analysis} />}
      </motion.div>
    </AnimatePresence>
  </Shell>;
}
