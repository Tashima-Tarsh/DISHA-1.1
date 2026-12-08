import React, { useState, useEffect, useCallback } from "react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { Plus, Truck, Save, Download, Share2, ShieldAlert, Clock } from "lucide-react";

export function MyTeams() {
  const { user } = useAuth();
  const [matchId, setMatchId] = useState("");
  const [teams, setTeams] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [viewing, setViewing] = useState<any | null>(null);

  const loadTeams = useCallback(async () => {
    if (!matchId) return;
    setLoading(true);
    try {
      const data = await api.listTeams(matchId);
      setTeams(data.teams || []);
    } catch (err: any) {
      setError(err?.message || "Failed to load teams");
    } finally {
      setLoading(false);
    }
  }, [matchId]);

  useEffect(() => {
    loadTeams();
  }, [loadTeams]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const name = (e.target as any).elements["team_name"].value;
    const mode = (e.target as any).elements["mode"].value;
    if (!name || !matchId) return;
    // In a real flow, the lineup payload comes from the optimizer. Here we persist
    try {
      await api.saveTeam({
        match_id: matchId,
        team_name: name,
        mode,
        lineup_payload: { players: [], captain: null, vice_captain: null, total_credits: 0, projected_points: 0 },
        credits_consumed: 0,
        expected_points: 0,
      });
      await loadTeams();
    } catch (err: any) {
      setError(err?.message || "Failed to save team");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-black text-white tracking-tight">My Teams</h2>
          <p className="text-sm text-slate-400">
            Saved Grand League and Small League lineups, isolated by your Cognito user and match ID. Persisted to AWS DynamoDB.
          </p>
        </div>
        {!user?.sub && (
          <div className="text-xs text-rose-400 font-mono">Not authenticated</div>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-rose-400 text-sm">
          {error}
        </div>
      )}

      <form onSubmit={handleSave} className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end bg-slate-900/50 p-5 rounded-2xl border border-white/10">
        <div className="flex flex-col gap-1">
          <label className="text-[10px] font-mono text-slate-400 uppercase">Team name</label>
          <input name="team_name" type="text" required className="px-3 py-2 rounded-xl bg-slate-800 border border-slate-600 text-white" placeholder="My GL Team" />
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-[10px] font-mono text-slate-400 uppercase">Contest type</label>
          <select name="mode" className="px-3 py-2 rounded-xl bg-slate-800 border border-slate-600 text-white">
            <option value="grand_league">Grand League</option>
            <option value="small_league">Small League</option>
          </select>
        </div>
        <button
          type="submit"
          className="px-4 py-2 rounded-xl bg-emerald-500 text-slate-950 font-black text-xs hover:bg-emerald-400 transition"
          disabled={!matchId}
        >
          <Save size={16} /> Save Team
        </button>
      </form>

      <div className="flex items-center gap-2">
        <label className="text-[10px] font-mono text-slate-400 uppercase">Match context</label>
        <input
          value={matchId}
          onChange={(e) => setMatchId(e.target.value)}
          className="flex-1 px-3 py-2 rounded-xl bg-slate-800 border border-slate-600 text-white text-sm"
          placeholder="Enter match_id"
        />
        <button
          onClick={loadTeams}
          disabled={loading || !matchId}
          className="px-3 py-2 rounded-xl bg-slate-800 border border-slate-600 text-white text-xs hover:bg-slate-700 disabled:opacity-50"
        >
          <Clock size={16} /> Load
        </button>
      </div>

      <div>
        <h3 className="text-sm font-bold text-slate-300 mb-3 uppercase tracking-wider">Saved teams for match {matchId || "—"}</h3>
        {loading ? (
          <div className="text-slate-400 text-sm font-mono">Loading…</div>
        ) : teams.length === 0 ? (
          <div className="rounded-xl border border-dashed border-white/10 bg-slate-800/30 p-8 text-center text-slate-500 text-sm">
            No saved teams yet. Generate a Grand League or Small League lineup in the optimizer, then save it here.
          </div>
        ) : (
          <div className="space-y-3">
            {teams.map((t) => (
              <div
                key={t.team_id}
                className="rounded-xl border border-white/10 bg-slate-800/40 p-4 flex flex-col md:flex-row md:items-center justify-between gap-3"
              >
                <div>
                  <div className="font-bold text-white">{t.team_name}</div>
                  <div className="text-xs text-slate-400 flex items-center gap-2">
                    <span>{t.mode.replace("_", " ").toUpperCase()}</span>
                    <span>•</span>
                    <span>{new Date(t.created_at || t.updated_at).toLocaleString()}</span>
                  </div>
                </div>
                <div className="flex items-center gap-2 text-xs font-mono text-slate-300">
                  <span>Credits: {t.credits_consumed?.toFixed?.(1) ?? "—"}</span>
                  <span>Exp. pts: {t.expected_points?.toFixed?.(1) ?? "—"}</span>
                  <ShieldAlert size={14} className="text-cyan-400" />
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setViewing(t)}
                    className="px-3 py-1.5 rounded-lg border border-white/10 text-white text-[10px] font-mono hover:bg-white/10 transition"
                  >
                    <Truck size={14} /> View
                  </button>
                  <button
                    onClick={() => {
                      const data = JSON.stringify(t, null, 2);
                      const blob = new Blob([data], { type: "application/json" });
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement("a");
                      a.href = url;
                      a.download = `team-${t.team_id}.json`;
                      a.click();
                      URL.revokeObjectURL(url);
                    }}
                    className="px-3 py-1.5 rounded-lg border border-white/10 text-white text-[10px] font-mono hover:bg-white/10 transition"
                  >
                    <Download size={14} /> JSON
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {viewing && (
        <div className="fixed inset-0 z-50 bg-slate-900/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-white/10 rounded-2xl p-6 max-w-lg w-full shadow-2xl">
            <div className="flex justify-between items-start mb-4">
              <h3 className="font-bold text-white">Team: {viewing.team_name}</h3>
              <button
                onClick={() => setViewing(null)}
                className="text-slate-400 hover:text-white"
              >
                ✕
              </button>
            </div>
            <pre className="text-xs text-slate-300 overflow-auto max-h-64 font-mono">{JSON.stringify(viewing.lineup, null, 2)}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
