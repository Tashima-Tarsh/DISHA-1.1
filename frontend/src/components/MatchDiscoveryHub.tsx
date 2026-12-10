import { useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { MapPin, Clock, Target, Zap, TrendingUp, Wind, AlertCircle } from "lucide-react";
import { Match, Venue, TeamForm } from "../types";

interface Props {
  matches: Match[];
  venue: Venue | null;
  teamForm: TeamForm[];
  onSelectMatch: (match: Match) => void;
  loading: boolean;
  error: string | null;
}

export function MatchDiscoveryHub({ matches, venue, teamForm, onSelectMatch, loading, error }: Props) {
  const [filter, setFilter] = useState<"all" | "upcoming" | "live" | "completed">("all");

  const filtered = matches.filter((m) => {
    if (filter === "all") return true;
    return m.status === filter.toUpperCase();
  });

  const upcoming = matches.filter((m) => m.status === "UPCOMING").length;
  const live = matches.filter((m) => m.status === "LIVE").length;
  const completed = matches.filter((m) => m.status === "COMPLETED").length;

  return (
    <div className="space-y-6">
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-blue-600 to-blue-700 p-8 shadow-lg"
      >
        <div className="relative z-10">
          <h1 className="text-3xl font-bold text-white mb-2">Match Intelligence Hub</h1>
          <p className="text-blue-100 text-lg">
            Live cricket intelligence from ESPN — real-time matches, players, and venues
          </p>
        </div>
      </motion.div>

      {error && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3"
        >
          <AlertCircle className="w-5 h-5 text-red-600" />
          <div>
            <p className="font-semibold text-red-700">Failed to load ESPN data</p>
            <p className="text-sm text-red-500">{error}</p>
          </div>
        </motion.div>
      )}

      {teamForm.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {teamForm.map((tf) => (
            <motion.div
              key={tf.team}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              className="p-4 rounded-xl border border-slate-200 bg-white shadow-sm"
            >
              <p className="text-sm text-slate-500 mb-1">{tf.team}</p>
              <p className="text-2xl font-bold text-slate-900">{tf.wins_last_5}-{tf.losses_last_5}</p>
              <p className="text-xs text-slate-500 mt-1">{tf.form_trend}</p>
            </motion.div>
          ))}
        </div>
      )}

      {venue && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="p-6 rounded-xl border border-slate-200 bg-white shadow-sm"
        >
          <h3 className="font-semibold text-slate-900 mb-4">Venue Intelligence</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <p className="text-xs text-slate-500">Pitch Type</p>
              <p className="font-bold text-slate-900">{venue.pitch_type}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Favors</p>
              <p className="font-bold text-slate-900">{venue.conditions_favor}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Avg 1st Inns</p>
              <p className="font-bold text-slate-900">{venue.first_innings_avg}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Avg 2nd Inns</p>
              <p className="font-bold text-slate-900">{venue.second_innings_avg}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Pacer Wkts</p>
              <p className="font-bold text-slate-900">{venue.pacer_wicket_share}%</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Spinner Wkts</p>
              <p className="font-bold text-slate-900">{venue.spinner_wicket_share}%</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Weather</p>
              <p className="font-bold text-slate-900">{venue.weather}</p>
            </div>
            <div>
              <p className="text-xs text-slate-500">Dew Factor</p>
              <p className="font-bold text-slate-900">{venue.dew_factor}</p>
            </div>
          </div>
        </motion.div>
      )}

      <div className="flex gap-2">
        {(["all", "upcoming", "live", "completed"] as const).map((f) => (
          <motion.button
            key={f}
            onClick={() => setFilter(f)}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            className={`px-4 py-2 rounded-xl font-semibold text-sm transition-all ${
              filter === f
                ? "bg-blue-600 text-white"
                : "bg-white text-slate-600 border border-slate-200 hover:border-slate-300"
            }`}
          >
            {f.charAt(0).toUpperCase() + f.slice(1)}
            {f === "upcoming" && <span className="ml-2 bg-blue-100 px-2 py-0.5 rounded-full text-xs text-blue-700">{upcoming}</span>}
            {f === "live" && <span className="ml-2 bg-red-100 px-2 py-0.5 rounded-full text-xs text-red-700">{live}</span>}
            {f === "completed" && <span className="ml-2 bg-slate-100 px-2 py-0.5 rounded-full text-xs text-slate-700">{completed}</span>}
          </motion.button>
        ))}
      </div>

      <AnimatePresence mode="wait">
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map((match, idx) => (
            <motion.div
              key={match.id}
              layout
              initial={{ opacity: 0, y: 20, rotateX: -15 }}
              animate={{ opacity: 1, y: 0, rotateX: 0 }}
              exit={{ opacity: 0, y: -20, rotateX: 15 }}
              transition={{ delay: idx * 0.1, type: "spring", stiffness: 300, damping: 25 }}
              whileHover={{ y: -8, scale: 1.02 }}
              className="group"
            >
              <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-6 shadow-sm hover:shadow-md hover:border-blue-300/50 transition-all">
                <div className="absolute top-4 right-4">
                  <span
                    className={`px-3 py-1 rounded-full text-xs font-bold ${
                      match.status === "LIVE"
                        ? "bg-red-100 text-red-700 border border-red-200"
                        : match.status === "UPCOMING"
                        ? "bg-blue-100 text-blue-700 border border-blue-200"
                        : "bg-slate-100 text-slate-600 border border-slate-200"
                    }`}
                  >
                    {match.status}
                  </span>
                </div>

                <div className="mb-4">
                  <h3 className="text-xl font-bold text-slate-900 mb-1">
                    {match.teams[0]} vs {match.teams[1]}
                  </h3>
                  <p className="text-slate-600 text-sm">{match.competition}</p>
                  <p className="text-xs text-blue-600 mt-1">{match.format}</p>
                </div>

                <div className="space-y-3 mb-4">
                  <div className="flex items-center gap-2 text-slate-600 text-sm">
                    <Clock className="w-4 h-4 text-blue-500" />
                    <span>{new Date(match.start_utc).toLocaleString()}</span>
                  </div>
                  <div className="flex items-center gap-2 text-slate-600 text-sm">
                    <MapPin className="w-4 h-4 text-blue-500" />
                    <span className="truncate">{match.venue_name}</span>
                  </div>
                </div>

                {match.toss_winner && (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="mb-4 p-3 bg-slate-50 rounded-lg border border-slate-200"
                  >
                    <p className="text-sm text-slate-700">
                      <span className="font-semibold text-blue-600">{match.toss_winner}</span> won toss, elected to{" "}
                      <span className="font-semibold text-blue-600">{match.toss_decision}</span>
                    </p>
                  </motion.div>
                )}

                {!match.toss_winner && match.status === "UPCOMING" && (
                  <motion.div
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    className="mb-4 p-3 bg-slate-50 rounded-lg border border-slate-200"
                  >
                    <p className="text-sm text-slate-500">
                      Toss pending — playing XI available after toss
                    </p>
                  </motion.div>
                )}

                {match.scores && match.status === "LIVE" && (
                  <div className="mb-4 p-3 bg-slate-50 rounded-lg border border-slate-200">
                    <div className="space-y-2">
                      {match.teams.map((team, i) => {
                        const score = match.scores?.[i];
                        return (
                          <div key={team} className="flex justify-between text-sm">
                            <span className="text-slate-600">{team}</span>
                            <span className="font-bold text-slate-900">
                              {score?.score} {score?.score_info}
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                <motion.button
                  onClick={() => onSelectMatch(match)}
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  className="w-full py-2 px-4 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-lg transition-all shadow-md hover:shadow-blue-600/20"
                >
                  <div className="flex items-center justify-center gap-2">
                    <Zap className="w-4 h-4" />
                    Analyze Match
                  </div>
                </motion.button>
              </div>
            </motion.div>
          ))}
        </div>
      </AnimatePresence>

      {filtered.length === 0 && !loading && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="text-center py-12 text-slate-500">
          <p className="text-lg">No matches found in this category</p>
        </motion.div>
      )}

      {loading && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="text-center py-12">
          <motion.div
            animate={{ rotate: 360 }}
            transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
            className="inline-block w-8 h-8 border-2 border-blue-600 border-t-transparent rounded-full"
          />
        </motion.div>
      )}
    </div>
  );
}
