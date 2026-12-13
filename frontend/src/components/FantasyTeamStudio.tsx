import { useState, useMemo } from "react";
import { motion } from "motion/react";
import { Crown, Users, Target, Zap, TrendingUp, CheckCircle, AlertCircle, Lightbulb } from "lucide-react";
import { Player } from "../types";

interface Props {
  allPlayers: Player[];
  teamA: string;
  teamB: string;
  matchId: string;
  budget: number;
}

export function FantasyTeamStudio({ allPlayers, teamA, teamB, matchId, budget }: Props) {
  const [selectedPlayers, setSelectedPlayers] = useState<Set<string>>(new Set());
  const [captain, setCaptain] = useState<string | null>(null);
  const [viceCaptain, setViceCaptain] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"builder" | "lineups" | "analysis">("builder");
  const [autoSuggested, setAutoSuggested] = useState<boolean>(false);

  const lineupPlayers = useMemo(() => {
    return allPlayers.filter((p) => selectedPlayers.has(p.id));
  }, [selectedPlayers, allPlayers]);

  const composition = useMemo(() => {
    return {
      wk: lineupPlayers.filter((p) => p.role === "WK").length,
      bat: lineupPlayers.filter((p) => p.role === "BAT").length,
      ar: lineupPlayers.filter((p) => p.role === "AR").length,
      bowl: lineupPlayers.filter((p) => p.role === "BOWL").length,
    };
  }, [lineupPlayers]);

  const totalCredits = useMemo(() => {
    return lineupPlayers.reduce((sum, p) => sum + p.credits, 0);
  }, [lineupPlayers]);

  const expectedPoints = useMemo(() => {
    return lineupPlayers.reduce((sum, p) => sum + p.expected_points, 0);
  }, [lineupPlayers]);

  const teamACount = lineupPlayers.filter((p) => p.team === teamA).length;
  const teamBCount = lineupPlayers.filter((p) => p.team === teamB).length;

  const validation = useMemo(() => {
    const issues = [];
    if (!captain || !viceCaptain || captain === viceCaptain) issues.push("Select a captain and a different vice-captain");
    if (new Set(lineupPlayers.map(p => p.id)).size !== lineupPlayers.length) issues.push("Duplicate player IDs");
    if (lineupPlayers.length !== 11) issues.push(`Need ${11 - lineupPlayers.length} more players`);
    if (composition.wk < 1) issues.push("Need at least 1 wicketkeeper");
    if (composition.wk > 2) issues.push("Maximum 2 wicketkeepers");
    if (composition.bat < 3) issues.push("Need at least 3 batters");
    if (composition.bat > 5) issues.push("Maximum 5 batters");
    if (composition.ar < 1) issues.push("Need at least 1 all-rounder");
    if (composition.ar > 4) issues.push("Maximum 4 all-rounders");
    if (composition.bowl < 3) issues.push("Need at least 3 bowlers");
    if (composition.bowl > 5) issues.push("Maximum 5 bowlers");
    if (teamACount > 7) issues.push(`Max 7 from ${teamA}`);
    if (teamBCount > 7) issues.push(`Max 7 from ${teamB}`);
    if (totalCredits > budget) issues.push(`Exceeds budget by ₹${(totalCredits - budget).toFixed(1)}`);
    return { valid: issues.length === 0, issues };
  }, [captain, viceCaptain, lineupPlayers, composition, teamACount, teamBCount, totalCredits, budget, teamA, teamB]);

  const lowOwnershipCaptains = useMemo(() => {
    return allPlayers
      .filter((p) => p.selection_pct < 30)
      .sort((a, b) => b.expected_points - a.expected_points)
      .slice(0, 5);
  }, [allPlayers]);

  const generatedLineups = useMemo(() => {
    if (!validation.valid) return [];
    const captainPlayer = lineupPlayers.find((p) => p.id === captain);
    const viceCaptainPlayer = lineupPlayers.find((p) => p.id === viceCaptain);
    if (!captainPlayer || !viceCaptainPlayer) return [];
    return [
      {
        id: `lineup-${matchId}-${captainPlayer.id}-${viceCaptainPlayer.id}`,
        players: lineupPlayers,
        captain: captainPlayer,
        vice_captain: viceCaptainPlayer,
        total_credits: totalCredits,
        composition,
        expected_points: expectedPoints,
        ownership_penalty: lineupPlayers.reduce((s, p) => s + p.selection_pct, 0) / 11,
        uniqueness_score: 100 - (lineupPlayers.reduce((s, p) => s + p.selection_pct, 0) / 11),
      },
    ];
  }, [validation.valid, lineupPlayers, captain, viceCaptain, totalCredits, composition, expectedPoints, matchId]);

  const handleAutoSuggest = () => {
    const captains = lowOwnershipCaptains;
    if (captains.length === 0) return;

    const cap = captains[0];
    const vc = allPlayers
      .filter((p) => p.id !== cap.id && p.selection_pct < 40)
      .sort((a, b) => b.expected_points - a.expected_points)[0];

    if (!cap || !vc) return;

    setSelectedPlayers(new Set([cap.id, vc.id]));
    setCaptain(cap.id);
    setViceCaptain(vc.id);
    setAutoSuggested(true);
  };

  const togglePlayer = (playerId: string) => {
    const newSelected = new Set(selectedPlayers);
    if (newSelected.has(playerId)) {
      newSelected.delete(playerId);
      if (captain === playerId) setCaptain(null);
      if (viceCaptain === playerId) setViceCaptain(null);
    } else {
      if (newSelected.size < 11) {
        newSelected.add(playerId);
      }
    }
    setSelectedPlayers(newSelected);
    setAutoSuggested(false);
  };

  const toggleCaptain = (playerId: string) => {
    if (captain === playerId) {
      setCaptain(null);
    } else {
      setCaptain(playerId);
      if (viceCaptain === playerId) setViceCaptain(null);
    }
    setAutoSuggested(false);
  };

  const toggleViceCaptain = (playerId: string) => {
    if (viceCaptain === playerId) {
      setViceCaptain(null);
    } else {
      setViceCaptain(playerId);
      if (captain === playerId) setCaptain(null);
    }
    setAutoSuggested(false);
  };

  const captain_player = lineupPlayers.find((p) => p.id === captain);
  const vice_captain_player = lineupPlayers.find((p) => p.id === viceCaptain);

  return (
    <div className="space-y-6">
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="space-y-2">
        <h2 className="text-2xl font-bold text-slate-900">Fantasy Team Studio</h2>
        <p className="text-slate-600">
          Manual draft only · {budget} credits · Playing XI not verified
        </p>
      </motion.div>

      <div className="flex gap-2">
        {[
          { id: "builder", label: "Team Builder", icon: Users },
          { id: "lineups", label: "Lineups", icon: Target },
          { id: "analysis", label: "Analysis", icon: TrendingUp },
        ].map((tab) => {
          const Icon = tab.icon;
          return (
            <motion.button
              key={tab.id}
              onClick={() => setViewMode(tab.id as any)}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg font-semibold text-sm transition-all ${
                viewMode === tab.id
                  ? "bg-blue-600 text-white"
                  : "bg-white text-slate-600 border border-slate-200 hover:border-slate-300"
              }`}
            >
              <Icon className="w-4 h-4" />
              {tab.label}
            </motion.button>
          );
        })}
      </div>

      {viewMode === "builder" && (
        <div className="space-y-4">
          <motion.div
            layout
            className={`p-4 rounded-xl border ${
              validation.valid
                ? "bg-green-50 border-green-200"
                : "bg-red-50 border-red-200"
            }`}
          >
            <div className="flex items-center gap-2 mb-3">
              {validation.valid ? (
                <CheckCircle className="w-5 h-5 text-green-600" />
              ) : (
                <AlertCircle className="w-5 h-5 text-red-600" />
              )}
              <span className={`font-semibold ${validation.valid ? "text-green-700" : "text-red-700"}`}>
                {validation.valid ? "Draft constraints met" : "Draft incomplete"}
              </span>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-2 text-sm">
              <div>
                <p className="text-slate-500">Players</p>
                <p className="font-bold text-slate-900">{lineupPlayers.length}/11</p>
              </div>
              <div>
                <p className="text-slate-500">Credits</p>
                <p className="font-bold text-slate-900">{totalCredits.toFixed(1)}/{budget}</p>
              </div>
              <div>
                <p className="text-slate-500">{teamA}</p>
                <p className="font-bold text-slate-900">{teamACount}/7</p>
              </div>
              <div>
                <p className="text-slate-500">{teamB}</p>
                <p className="font-bold text-slate-900">{teamBCount}/7</p>
              </div>
              <div>
                <p className="text-slate-500">Budget</p>
                <p className="font-bold text-slate-900">₹{budget}</p>
              </div>
            </div>
            {validation.issues.length > 0 && (
              <div className="mt-3 pt-3 border-t border-red-100">
                {validation.issues.map((issue, i) => (
                  <p key={i} className="text-xs text-red-600">
                    • {issue}
                  </p>
                ))}
              </div>
            )}
          </motion.div>

          <div className="grid grid-cols-4 gap-2">
            {[
              { label: "WK", value: composition.wk, max: 2 },
              { label: "BAT", value: composition.bat, max: 5 },
              { label: "AR", value: composition.ar, max: 4 },
              { label: "BOWL", value: composition.bowl, max: 5 },
            ].map((role) => (
              <motion.div
                key={role.label}
                className={`p-3 rounded-lg text-center border ${
                  role.value >= 1 && role.value <= role.max
                    ? "bg-green-50 border-green-200"
                    : "bg-white border-slate-200"
                }`}
              >
                <p className="text-xs text-slate-500">{role.label}</p>
                <p className="text-lg font-bold text-slate-900">{role.value}/{role.max}</p>
              </motion.div>
            ))}
          </div>

          {(!autoSuggested && lowOwnershipCaptains.length > 0) && (
            <motion.button
              onClick={handleAutoSuggest}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              className="w-full py-3 bg-gradient-to-r from-yellow-400 to-orange-500 text-white font-semibold rounded-lg transition-all shadow-md hover:shadow-yellow-400/20 flex items-center justify-center gap-2"
            >
              <Lightbulb className="w-4 h-4" />
              Auto-suggest low-ownership captain
            </motion.button>
          )}

          {captain_player && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="p-4 bg-yellow-50 border border-yellow-200 rounded-lg"
            >
              <div className="flex items-center gap-2 mb-2">
                <Crown className="w-5 h-5 text-yellow-600" />
                <span className="font-semibold text-yellow-700">Captain: {captain_player.name}</span>
                <span className="ml-2 px-2 py-0.5 rounded text-xs bg-yellow-100 text-yellow-700">
                  {captain_player.selection_pct}% owned
                </span>
              </div>
              <p className="text-sm text-slate-600">
                Expected Points: {(captain_player.expected_points * 2).toFixed(1)} (2× multiplier)
              </p>
            </motion.div>
          )}

          {vice_captain_player && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="p-4 bg-blue-50 border border-blue-200 rounded-lg"
            >
              <div className="flex items-center gap-2 mb-2">
                <Zap className="w-5 h-5 text-blue-600" />
                <span className="font-semibold text-blue-700">Vice-captain: {vice_captain_player.name}</span>
                <span className="ml-2 px-2 py-0.5 rounded text-xs bg-blue-100 text-blue-700">
                  {vice_captain_player.selection_pct}% owned
                </span>
              </div>
              <p className="text-sm text-slate-600">
                Expected Points: {(vice_captain_player.expected_points * 1.5).toFixed(1)} (1.5× multiplier)
              </p>
            </motion.div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {allPlayers.map((player) => (
              <motion.div
                key={player.id}
                layout
                className={`p-3 rounded-lg border cursor-pointer transition-all ${
                  selectedPlayers.has(player.id)
                    ? "bg-green-50 border-green-200"
                    : "bg-white border-slate-200 hover:border-slate-300"
                }`}
                onClick={() => togglePlayer(player.id)}
              >
                <div className="flex justify-between items-start mb-2">
                  <div>
                    <p className="font-semibold text-slate-900">{player.name}</p>
                    <p className="text-xs text-slate-600">
                      {player.role} • {player.team}
                    </p>
                    <p className="text-xs text-slate-500">{player.selection_pct}% owned</p>
                  </div>
                  <motion.div
                    animate={{ scale: selectedPlayers.has(player.id) ? 1 : 0 }}
                    className="w-5 h-5 bg-green-600 rounded-full flex items-center justify-center"
                  >
                    <CheckCircle className="w-3 h-3 text-white" />
                  </motion.div>
                </div>
                <div className="grid grid-cols-2 gap-1 text-xs mb-2">
                  <div>
                    <p className="text-slate-500">Credits</p>
                    <p className="font-bold text-slate-900">{player.credits}</p>
                  </div>
                  <div>
                    <p className="text-slate-500">Expected</p>
                    <p className="font-bold text-green-600">{player.expected_points.toFixed(1)}</p>
                  </div>
                </div>
                {selectedPlayers.has(player.id) && (
                  <div className="flex gap-1">
                    <motion.button
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleCaptain(player.id);
                      }}
                      whileHover={{ scale: 1.05 }}
                      whileTap={{ scale: 0.95 }}
                      className={`flex-1 py-1 rounded text-xs font-semibold transition-all ${
                        captain === player.id
                          ? "bg-yellow-100 text-yellow-700"
                          : "bg-slate-100 hover:bg-slate-200 text-slate-700"
                      }`}
                    >
                      C
                    </motion.button>
                    <motion.button
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleViceCaptain(player.id);
                      }}
                      whileHover={{ scale: 1.05 }}
                      whileTap={{ scale: 0.95 }}
                      className={`flex-1 py-1 rounded text-xs font-semibold transition-all ${
                        viceCaptain === player.id
                          ? "bg-blue-100 text-blue-700"
                          : "bg-slate-100 hover:bg-slate-200 text-slate-700"
                      }`}
                    >
                      VC
                    </motion.button>
                  </div>
                )}
              </motion.div>
            ))}
          </div>
        </div>
      )}

      {viewMode === "lineups" && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
          {generatedLineups.length === 0 ? (
            <div className="text-center py-12 text-slate-500">
              <p>Select 11 players and assign captain/vice-captain to generate lineups</p>
            </div>
          ) : (
            generatedLineups.map((lineup) => (
              <motion.div
                key={lineup.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className="p-6 bg-green-50 border border-green-200 rounded-lg"
              >
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
                  <div>
                    <p className="text-slate-500 text-sm">Total Credits</p>
                    <p className="text-2xl font-bold text-slate-900">{lineup.total_credits.toFixed(1)}/{budget}</p>
                  </div>
                  <div>
                    <p className="text-slate-500 text-sm">Expected Points</p>
                    <p className="text-2xl font-bold text-green-600">{lineup.expected_points.toFixed(1)}</p>
                  </div>
                  <div>
                    <p className="text-slate-500 text-sm">Ownership Penalty</p>
                    <p className="text-2xl font-bold text-yellow-600">{lineup.ownership_penalty.toFixed(1)}%</p>
                  </div>
                  <div>
                    <p className="text-slate-500 text-sm">Uniqueness Score</p>
                    <p className="text-2xl font-bold text-green-600">{lineup.uniqueness_score.toFixed(1)}</p>
                  </div>
                </div>
                <div className="space-y-2">
                  <p className="text-sm text-slate-700">
                    <span className="font-semibold text-slate-900">Captain:</span> {lineup.captain.name} (
                    {lineup.captain.selection_pct}% owned) •{" "}
                    <span className="font-semibold text-slate-900">Vice-captain:</span> {lineup.vice_captain.name} (
                    {lineup.vice_captain.selection_pct}% owned)
                  </p>
                  <p className="text-sm text-slate-700">
                    <span className="font-semibold text-slate-900">Composition:</span> {lineup.composition.wk} WK,{" "}
                    {lineup.composition.bat} BAT, {lineup.composition.ar} AR, {lineup.composition.bowl} BOWL
                  </p>
                </div>
              </motion.div>
            ))
          )}
        </motion.div>
      )}

      {viewMode === "analysis" && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 bg-white border border-slate-200 rounded-lg shadow-sm">
              <h3 className="font-semibold text-slate-900 mb-3">Top Expected Points</h3>
              <div className="space-y-2">
                {allPlayers
                  .sort((a, b) => b.expected_points - a.expected_points)
                  .slice(0, 5)
                  .map((p, i) => (
                    <div key={p.id} className="flex justify-between text-sm">
                      <span className="text-slate-600">
                        {i + 1}. {p.name}
                      </span>
                      <span className="font-bold text-green-600">{p.expected_points.toFixed(1)}</span>
                    </div>
                  ))}
              </div>
            </div>
            <div className="p-4 bg-white border border-slate-200 rounded-lg shadow-sm">
              <h3 className="font-semibold text-slate-900 mb-3">Best Value (Points/Credits)</h3>
              <div className="space-y-2">
                {allPlayers
                  .map((p) => ({ ...p, value: p.expected_points / p.credits }))
                  .sort((a, b) => b.value - a.value)
                  .slice(0, 5)
                  .map((p, i) => (
                    <div key={p.id} className="flex justify-between text-sm">
                      <span className="text-slate-600">
                        {i + 1}. {p.name}
                      </span>
                      <span className="font-bold text-green-600">{p.value.toFixed(2)}</span>
                    </div>
                  ))}
              </div>
            </div>
            <div className="p-4 bg-white border border-slate-200 rounded-lg shadow-sm">
              <h3 className="font-semibold text-slate-900 mb-3">Low Ownership Captains</h3>
              <div className="space-y-2">
                {lowOwnershipCaptains.map((p, i) => (
                  <div key={p.id} className="flex justify-between text-sm">
                    <span className="text-slate-600">
                      {i + 1}. {p.name}
                    </span>
                    <span className="font-bold text-yellow-600">{p.selection_pct}% owned</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </motion.div>
      )}
    </div>
  );
}
