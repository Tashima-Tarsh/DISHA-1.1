import { useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { ChevronRight, Loader } from "lucide-react";
import { MatchDiscoveryHub } from "./MatchDiscoveryHub";
import { PlayerIntelligenceCenter } from "./PlayerIntelligenceCenter";
import { FantasyTeamStudio } from "./FantasyTeamStudio";
import { useESPNData } from "../hooks/useESPNData";
import { Match } from "../types";

type Stage = "discovery" | "intelligence" | "team" | "review";

export function CricketIntelligencePlatform() {
  const { matches, context, loading, error, loadMatchContext } = useESPNData();
  const [stage, setStage] = useState<Stage>("discovery");
  const [selectedMatch, setSelectedMatch] = useState<Match | null>(null);

  const handleSelectMatch = async (match: Match) => {
    setSelectedMatch(match);
    setStage("intelligence");
    await loadMatchContext(match);
  };

  const stages = [
    { id: "discovery", label: "Match Discovery", icon: "\u{1F3CC}" },
    { id: "intelligence", label: "Player Intelligence", icon: "\u{1F4CA}" },
    { id: "team", label: "Team Builder", icon: "\u{2B50}" },
    { id: "review", label: "Review & Submit", icon: "\u{2714}" },
  ];

  const currentStageIndex = stages.findIndex((s) => s.id === stage);
  const budget = context?.budget ?? 83;

  return (
    <div className="min-h-screen bg-white text-slate-900 p-6">
      <div className="max-w-7xl mx-auto">
        <motion.div
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-8"
        >
          <h1 className="text-3xl font-bold text-slate-900 mb-2">Cricket Intelligence Platform</h1>
          <p className="text-slate-600 text-lg">
            Live match analysis and GL lineup optimization from ESPN data
          </p>
        </motion.div>

        <div className="flex gap-2 mb-8 overflow-x-auto pb-2">
          {stages.map((s, idx) => (
            <motion.button
              key={s.id}
              onClick={() => {
                if (idx <= currentStageIndex || (selectedMatch && idx === 1)) {
                  setStage(s.id as Stage);
                }
              }}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              disabled={idx > currentStageIndex && !selectedMatch}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg font-semibold text-sm whitespace-nowrap transition-all ${
                stage === s.id
                  ? "bg-blue-600 text-white"
                  : idx < currentStageIndex
                  ? "bg-slate-100 text-slate-600 border border-slate-200 hover:border-slate-300 cursor-pointer"
                  : "bg-slate-50 text-slate-400 border border-slate-200 cursor-not-allowed opacity-60"
              }`}
            >
              <span className="text-lg">{s.icon}</span>
              {s.label}
              {idx < currentStageIndex && <ChevronRight className="w-4 h-4" />}
            </motion.button>
          ))}
        </div>

        {loading && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex items-center justify-center py-12"
          >
            <motion.div
              animate={{ rotate: 360 }}
              transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
              className="w-8 h-8 border-2 border-blue-600 border-t-transparent rounded-full"
            />
          </motion.div>
        )}

        <AnimatePresence mode="wait">
          {!loading && (
            <motion.div
              key={stage}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ type: "spring", stiffness: 300, damping: 25 }}
            >
              {stage === "discovery" && (
                <MatchDiscoveryHub
                  matches={matches}
                  venue={context?.venue ?? null}
                  teamForm={context?.teamForm ?? []}
                  onSelectMatch={handleSelectMatch}
                  loading={loading}
                  error={error}
                />
              )}

              {stage === "intelligence" && selectedMatch && context && (
                <div className="space-y-6">
                  <motion.button
                    onClick={() => setStage("discovery")}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    className="px-4 py-2 bg-slate-100 border border-slate-200 rounded-lg text-slate-600 hover:border-slate-300 transition-all"
                  >
                    ← Back to Matches
                  </motion.button>
                  <PlayerIntelligenceCenter
                    players={context.players}
                    context={context}
                    onSelectPlayer={() => {}}
                  />
                  <motion.button
                    onClick={() => setStage("team")}
                    disabled={context.players.length === 0}
                    whileHover={{ scale: 1 }}
                    whileTap={{ scale: 1 }}
                    className={`px-6 py-3 rounded-lg font-semibold transition-all ${
                      context.players.length > 0
                        ? "bg-blue-600 text-white shadow-md hover:shadow-blue-600/50 cursor-pointer"
                        : "bg-slate-100 text-slate-400 cursor-not-allowed opacity-50"
                    }`}
                  >
                    Continue to Team Builder ({context.players.length} players)
                  </motion.button>
                </div>
              )}

              {stage === "team" && selectedMatch && context && (
                <div className="space-y-6">
                  <motion.button
                    onClick={() => setStage("intelligence")}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    className="px-4 py-2 bg-slate-100 border border-slate-200 rounded-lg text-slate-600 hover:border-slate-300 transition-all"
                  >
                    ← Back to Players
                  </motion.button>
                  <FantasyTeamStudio
                    allPlayers={context.players}
                    teamA={selectedMatch.teams[0]}
                    teamB={selectedMatch.teams[1]}
                    matchId={selectedMatch.id}
                    budget={budget}
                  />
                </div>
              )}

              {stage === "review" && selectedMatch && context && (
                <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
                  <motion.button
                    onClick={() => setStage("team")}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    className="px-4 py-2 bg-slate-100 border border-slate-200 rounded-lg text-slate-600 hover:border-slate-300 transition-all"
                  >
                    ← Back to Team Builder
                  </motion.button>
                  <div className="p-6 bg-blue-50 border border-blue-200 rounded-xl">
                    <h2 className="text-2xl font-bold text-slate-900 mb-4">Ready to Submit</h2>
                    <p className="text-slate-600 mb-4">
                      Your fantasy team is optimized for maximum points in this {selectedMatch.format} match at{" "}
                      {selectedMatch.venue_name}.
                    </p>
                    <motion.button
                      whileHover={{ scale: 1.05 }}
                      whileTap={{ scale: 0.95 }}
                      className="px-6 py-3 bg-blue-600 text-white font-semibold rounded-lg shadow-md hover:shadow-blue-600/50 transition-all"
                    >
                      Submit to Dream11
                    </motion.button>
                  </div>
                </motion.div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
