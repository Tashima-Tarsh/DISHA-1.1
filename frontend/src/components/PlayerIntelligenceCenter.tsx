import { useState, useMemo } from "react";
import { motion, AnimatePresence } from "motion/react";
import { Users, Target, BarChart3, Zap, TrendingUp, AlertCircle } from "lucide-react";
import { Player, MatchContext } from "../types";

interface Props {
  players: Player[];
  context: MatchContext;
  onSelectPlayer: (playerId: string) => void;
}

export function PlayerIntelligenceCenter({ players, context, onSelectPlayer }: Props) {
  const [teamA, teamB] = context.match.teams;
  const [filter, setFilter] = useState<"all" | "wk" | "bat" | "ar" | "bowl">("all");
  const [sortBy, setSortBy] = useState<"points" | "credits" | "form" | "ownership">("points");

  const roleFilters = [
    { id: "all", label: "All Players", icon: Users },
    { id: "wk", label: "Wicketkeepers", icon: Target },
    { id: "bat", label: "Batters", icon: BarChart3 },
    { id: "ar", label: "All-rounders", icon: Zap },
    { id: "bowl", label: "Bowlers", icon: TrendingUp },
  ];

  const filtered = useMemo(() => {
    return players
      .filter((p) => filter === "all" || p.role.toLowerCase() === filter)
      .sort((a, b) => {
        switch (sortBy) {
          case "credits":
            return b.credits - a.credits;
          case "form":
            return (b.historical_points ?? -Infinity) - (a.historical_points ?? -Infinity);
          case "ownership":
            return b.selection_pct - a.selection_pct;
          default:
            return b.expected_points - a.expected_points;
        }
      });
  }, [players, filter, sortBy]);

  const teamAPlayers = players.filter((p) => p.team === teamA);
  const teamBPlayers = players.filter((p) => p.team === teamB);

  return (
    <div className="space-y-6">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="space-y-2">
        <h2 className="text-2xl font-bold text-slate-900">Player Intelligence Center</h2>
        <p className="text-slate-600">
          Comprehensive player analysis — {context.match.format} at {context.match.venue_name}
        </p>
      </motion.div>

      <div className="grid grid-cols-2 gap-4">
        {[
          { team: teamA, players: teamAPlayers },
          { team: teamB, players: teamBPlayers },
        ].map(({ team, players: teamPlayers }) => (
          <motion.div
            key={team}
            initial={{ opacity: 0, x: team === teamA ? -20 : 20 }}
            animate={{ opacity: 1, x: 0 }}
            className={`p-4 rounded-xl border border-slate-200 bg-white shadow-sm`}
          >
            <p className="text-sm text-slate-500 mb-1">{team}</p>
            <p className="text-2xl font-bold text-slate-900">{teamPlayers.length} Players</p>
            <p className="text-xs text-slate-500 mt-1">
              Mean projection · {teamPlayers.length ? (teamPlayers.reduce((s, p) => s + p.expected_points, 0) / teamPlayers.length).toFixed(1) : "Unavailable"}
            </p>
          </motion.div>
        ))}
      </div>

      <div className="space-y-3">
        <div className="flex gap-2 overflow-x-auto pb-2">
          {roleFilters.map((rf) => {
            const Icon = rf.icon;
            return (
              <motion.button
                key={rf.id}
                onClick={() => setFilter(rf.id as any)}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg font-semibold text-sm whitespace-nowrap transition-all ${
                  filter === rf.id
                    ? "bg-blue-600 text-white"
                    : "bg-white text-slate-600 border border-slate-200 hover:border-slate-300"
                }`}
              >
                <Icon className="w-4 h-4" />
                {rf.label}
              </motion.button>
            );
          })}
        </div>

        <div className="flex gap-2">
          {["points", "credits", "form", "ownership"].map((sort) => (
            <motion.button
              key={sort}
              onClick={() => setSortBy(sort as any)}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                sortBy === sort
                  ? "bg-blue-600 text-white"
                  : "bg-white text-slate-600 border border-slate-200 hover:border-slate-300"
              }`}
            >
              {sort.charAt(0).toUpperCase() + sort.slice(1)}
            </motion.button>
          ))}
        </div>
      </div>

      <AnimatePresence mode="wait">
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map((player, idx) => (
            <motion.div
              key={player.id}
              layout
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ delay: idx * 0.05, type: "spring", stiffness: 300, damping: 25 }}
              whileHover={{ y: -5 }}
              className="group"
            >
              <motion.div
                className="relative overflow-hidden rounded-xl p-4 cursor-pointer transition-all border border-slate-200 bg-white shadow-sm hover:border-blue-300 hover:shadow-md"
              >
                <div className="space-y-2">
                  <div>
                    <h3 className="font-bold text-slate-900 text-lg">{player.name}</h3>
                    <p className="text-sm text-slate-600">
                      {player.role} • {player.team}
                    </p>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="bg-slate-50 rounded p-2">
                      <p className="text-slate-500">Credits</p>
                      <p className="font-bold text-slate-900">{player.credits}</p>
                    </div>
                    <div className="bg-slate-50 rounded p-2">
                      <p className="text-slate-500">Hist. Points</p>
                      <p className="font-bold text-slate-900">{player.historical_points ?? "Unavailable"}</p>
                    </div>
                    <div className="bg-slate-50 rounded p-2">
                      <p className="text-slate-500">Selection</p>
                      <p className="font-bold text-blue-600">{player.selection_pct}%</p>
                    </div>
                    <div className="bg-slate-50 rounded p-2">
                      <p className="text-slate-500">Expected</p>
                      <p className="font-bold text-blue-600">{player.expected_points.toFixed(1)}</p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <div className="flex-1 h-1.5 bg-slate-200 rounded-full overflow-hidden">
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${Math.min(100, (player.expected_points / 100) * 100)}%` }}
                        className={`h-full ${
                          player.expected_points >= 70
                            ? "bg-blue-600"
                            : player.expected_points >= 50
                            ? "bg-yellow-500"
                            : "bg-red-500"
                        }`}
                      />
                    </div>
                    <span className="text-xs font-semibold text-slate-600">{player.form}</span>
                  </div>

                  <div className="flex items-center gap-1 text-xs text-slate-500">
                    <AlertCircle className="w-3 h-3" />
                    <span>Uncertainty: {typeof player.performance_uncertainty === "number" ? player.performance_uncertainty.toFixed(1) + "%" : "Unavailable"}</span>
                  </div>
                </div>

                <motion.button
                  onClick={() => onSelectPlayer(player.id)}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  className="mt-3 w-full py-2 rounded-lg font-semibold text-sm transition-all bg-white border border-slate-200 hover:bg-slate-50 text-slate-700"
                >
                  Select
                </motion.button>
              </motion.div>
            </motion.div>
          ))}
        </div>
      </AnimatePresence>

      {filtered.length === 0 && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="text-center py-12 text-slate-500">
          <p className="text-lg">No players found in this category</p>
        </motion.div>
      )}
    </div>
  );
}
