import { CloudWorkspace } from "./CloudWorkspace";
import React, { useState, lazy, Suspense } from "react";
import { RefreshCw } from "lucide-react";
import { MatchContextProvider, useMatchContext } from "./context/MatchContext";
import { AppShell } from "./components/AppShell";
import { MatchSetupModal } from "./components/MatchSetupModal";
import { WorkspaceBoundary } from "./components/WorkspaceBoundary";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { Login } from "./views/Login";

const MyTeams = lazy(() => import("./views/MyTeams").then((m) => ({ default: m.MyTeams })));
const MatchPrepStudio = lazy(() => import("./views/MatchPrepStudio").then((m) => ({ default: m.MatchPrepStudio })));
const CommandCenter = lazy(() => import("./views/CommandCenter").then((m) => ({ default: m.CommandCenter })));
const MatchStudio = lazy(() => import("./views/MatchStudio").then((m) => ({ default: m.MatchStudio })));
const BallByBallLab = lazy(() => import("./views/BallByBallLab").then((m) => ({ default: m.BallByBallLab })));
const MatchArchive = lazy(() => import("./views/MatchArchive").then((m) => ({ default: m.MatchArchive })));
const PitchLab = lazy(() => import("./views/PitchLab").then((m) => ({ default: m.PitchLab })));
const BattleArena = lazy(() => import("./views/BattleArena").then((m) => ({ default: m.BattleArena })));
const FieldStrategy = lazy(() => import("./views/FieldStrategy").then((m) => ({ default: m.FieldStrategy })));
const GamePlan = lazy(() => import("./views/GamePlan").then((m) => ({ default: m.GamePlan })));
const PlayerIntel = lazy(() => import("./views/PlayerIntel").then((m) => ({ default: m.PlayerIntel })));
const ScenarioLab = lazy(() => import("./views/ScenarioLab").then((m) => ({ default: m.ScenarioLab })));
const FantasyLab = lazy(() => import("./views/FantasyLab").then((m) => ({ default: m.FantasyLab })));
const UniqueEngineView = lazy(() => import("./views/UniqueEngineView").then((m) => ({ default: m.UniqueEngineView })));
const AIAnalyst = lazy(() => import("./views/AIAnalyst").then((m) => ({ default: m.AIAnalyst })));
const SettingsProviders = lazy(() => import("./views/SettingsProviders").then((m) => ({ default: m.SettingsProviders })));
const ValueBetsOracle = lazy(() => import("./views/ValueBetsOracle").then((m) => ({ default: m.ValueBetsOracle })));
const PlayerPropsOracle = lazy(() => import("./views/PlayerPropsOracle").then((m) => ({ default: m.PlayerPropsOracle })));
const TeamDeepDiveOracle = lazy(() => import("./views/TeamDeepDiveOracle").then((m) => ({ default: m.TeamDeepDiveOracle })));

import { MatchInfo, WorkspaceTab } from "./types";

const MainAppContent: React.FC = () => {
  const { logout } = useAuth();
  const {
    stateStatus,
    stateError,
    activeTab,
    setActiveTab,
    currentMatch,
    setCurrentMatch,
    currentPlayers,
    currentBattles,
    currentLineups,
    currentProviders,
    navigateToWorkspace,
    lastUpdated,
    refreshState,
  } = useMatchContext();

  const [isMatchSetupOpen, setIsMatchSetupOpen] = useState<boolean>(false);

  const handleApplyMatch = (newMatch: MatchInfo) => {
    void refreshState(newMatch.id);
  };

  return (
    <AppShell onOpenMatchSetup={() => setIsMatchSetupOpen(true)} onLogout={logout}>
      <WorkspaceBoundary workspace={activeTab}>
      <Suspense fallback={<p role="status">Loading workspace...</p>}>
        {stateStatus === "loading" && (
          <div role="status" className="mb-4 flex items-center gap-3 rounded-lg border border-cyan-500/20 bg-slate-900/80 px-4 py-3 text-sm text-cyan-300">
            <div className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />
            <span>Synchronising fixture telemetry, lineups and models...</span>
          </div>
        )}
        {stateStatus === "error" && (
          <div role="alert" className="mb-4 flex items-center justify-between rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm text-amber-300">
            <span>{stateError || "Fixture telemetry error."}</span>
            <button type="button" onClick={() => setIsMatchSetupOpen(true)} className="rounded bg-amber-500/20 px-3 py-1 text-xs border border-amber-500/40 hover:bg-amber-500/30">
              Open Match Setup
            </button>
          </div>
        )}
        <div className="mb-3 flex items-center justify-between rounded-xl border border-white/10 bg-slate-900/80 px-4 py-2.5 text-xs font-mono shadow-sm backdrop-blur">
          <div className="flex items-center gap-2">
            <span className={`flex items-center gap-1.5 ${stateStatus === "ready" ? "text-emerald-400" : stateStatus === "error" ? "text-rose-400" : "text-amber-400"}`}>
              <span className={`h-1.5 w-1.5 rounded-full animate-pulse bg-current`} />
              {stateStatus === "ready" ? "Local Engine Online" : stateStatus === "error" ? "Engine Unreachable" : "Synchronising…"}
            </span>
            {currentMatch.id && (
              <span className="text-slate-400">• Fixture {currentMatch.id}</span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {lastUpdated && (
              <span className="text-slate-400">
                Refreshed {new Date(lastUpdated).toLocaleTimeString()}
              </span>
            )}
            <button
              type="button"
              disabled={stateStatus === "loading"}
              onClick={() => void refreshState()}
              className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-slate-300 hover:bg-white/10 hover:text-white disabled:opacity-50 transition"
              title="Force refresh fixture data"
            >
              <RefreshCw size={12} />
              <span className="ml-1">Refresh</span>
            </button>
          </div>
        </div>
        {!currentMatch.id && activeTab !== "providers" && activeTab !== "ai-analyst" && activeTab !== "pitch-lab" && activeTab !== "match-studio" && activeTab !== "series-intelligence" && activeTab !== "value-bets" && activeTab !== "player-props" && activeTab !== "team-deep-dive" && activeTab !== "my-teams" && activeTab !== "match-prep-studio" && (
          <div className="mb-4 rounded-xl border border-white/10 bg-gradient-to-r from-slate-900 to-indigo-950/40 p-5 text-white flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <h3 className="font-bold text-base text-amber-300 flex items-center gap-2">
                <span>⚡</span> No Active Fixture Connected
              </h3>
              <p className="text-xs text-slate-300">
                Register a fixture in Match Preparation Studio, or select an archived match to unlock full tactical analysis and Grand League lineup generation.
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => setIsMatchSetupOpen(true)}
                className="px-4 py-2 text-xs font-bold rounded-lg bg-emerald-500 text-slate-950 hover:bg-emerald-400 transition"
              >
                Match Preparation Studio
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("series-intelligence")}
                className="px-3 py-2 text-xs rounded-lg border border-white/20 text-white hover:bg-white/10 transition"
              >
                Match Archive
              </button>
            </div>
          </div>
        )}
        {activeTab === "command-center" && (
          <CommandCenter match={currentMatch} players={currentPlayers} battles={currentBattles} onNavigate={(tab) => navigateToWorkspace(tab)} />
        )}
        {activeTab === "match-studio" && <MatchStudio />}
        {activeTab === "ball-by-ball" && <BallByBallLab />}
        {activeTab === "series-intelligence" && <MatchArchive currentMatch={currentMatch} />}
        {activeTab === "pitch-lab" && <PitchLab />}
        {activeTab === "battle-arena" && <BattleArena battles={currentBattles} trajectories={[]} />}
        {activeTab === "field-strategy" && <FieldStrategy />}
        {activeTab === "game-plan" && <GamePlan />}
        {activeTab === "player-intel" && <PlayerIntel players={currentPlayers} />}
        {activeTab === "scenario-lab" && <ScenarioLab />}
        {activeTab === "unique-engine" && <UniqueEngineView />}
        {activeTab === "fantasy-lab" && <FantasyLab lineups={currentLineups} players={currentPlayers} />}
        {activeTab === "ai-analyst" && <AIAnalyst />}
        {activeTab === "providers" && <SettingsProviders providers={currentProviders} />}
        {activeTab === "value-bets" && <ValueBetsOracle />}
        {activeTab === "player-props" && <PlayerPropsOracle />}
        {activeTab === "team-deep-dive" && <TeamDeepDiveOracle />}
        {activeTab === "my-teams" && <MyTeams />}
        {activeTab === "match-prep-studio" && <MatchPrepStudio />}
      </Suspense>
      </WorkspaceBoundary>
      <MatchSetupModal
        isOpen={isMatchSetupOpen}
        onClose={() => setIsMatchSetupOpen(false)}
        currentMatch={currentMatch}
        onApplyMatch={handleApplyMatch}
        players={currentPlayers}
      />
    </AppShell>
  );
};

export function AppInner() {
  const { authenticated, loading, user } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-[#060913] flex items-center justify-center">
        <div className="text-slate-400 font-mono text-sm">Authenticating…</div>
      </div>
    );
  }
  if (!authenticated) {
    return <Login onLogin={() => {}} />;
  }
  return <MainAppContent />;
}

export function App() {
  if (import.meta.env.VITE_CRICKET_CLOUD === "true") return <CloudWorkspace />;
  return (
    <AuthProvider>
      <MatchContextProvider>
        <AppInner />
      </MatchContextProvider>
    </AuthProvider>
  );
}

export default App;
