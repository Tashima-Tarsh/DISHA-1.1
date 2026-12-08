import React, { useState, useEffect } from "react";
import { useAuth } from "../context/AuthContext";
import { api } from "../lib/api";
import { Plus, User, Clock, ShieldAlert, Play, RotateCcw, CheckCircle2, AlertTriangle } from "lucide-react";

const ROLES: { id: "WK" | "BAT" | "AR" | "BOWL"; label: string }[] = [
  { id: "WK", label: "Wicketkeeper" },
  { id: "BAT", label: "Batter" },
  { id: "AR", label: "All-rounder" },
  { id: "BOWL", label: "Bowler" },
];

export function MatchPrepStudio() {
  const { user } = useAuth();
  const [stage, setStage] = useState<"register" | "pool" | "toss" | "xi" | "lifecycle">("register");
  const [matchId, setMatchId] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Register form
  const [reg, setReg] = useState({
    competition: "", format: "T20", match_date: "", home_team: "", away_team: "", venue: "", venue_city: ""
  });

  // Player pool
  const [players, setPlayers] = useState<{ id: string; name: string; team: string; role: string; credits: number; batting_style: string; batting_order_projected: number; expected_overs: number; projected_ownership?: number }[]>([
    { id: "", name: "", team: "", role: "BAT", credits: 9, batting_style: "RHB", batting_order_projected: 1, expected_overs: 0 },
  ]);
  const [fantasyCredits, setFantasyCredits] = useState(100);

  // Toss
  const [tossWinner, setTossWinner] = useState("");
  const [tossDecision, setTossDecision] = useState("bat");

  // XI
  const [homeXI, setHomeXI] = useState<string[]>([]);
  const [awayXI, setAwayXI] = useState<string[]>([]);

  const addPlayer = () => {
    setPlayers([
      ...players,
      { id: "", name: "", team: "", role: "BAT", credits: 9, batting_style: "RHB", batting_order_projected: players.length + 1, expected_overs: 0 },
    ]);
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setSuccess("");
    setLoading(true);
    try {
      await api.registerMatch({
        ...reg,
        match_id: matchId,
        source: "operator_registered",
        observation_timestamp: new Date().toISOString(),
      });
      setSuccess("Fixture registered at DISCOVERED.");
      setStage("pool");
    } catch (err: any) {
      setError(err?.message || "Registration failed");
    } finally { setLoading(false); }
  };

  const handlePool = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api.playerPool({
        match_id: matchId,
        players,
        fantasy_credits: fantasyCredits,
        source: "operator_entry",
        observation_timestamp: new Date().toISOString(),
      });
      setSuccess("Player pool registered at PLAYER_POOL_AVAILABLE.");
      setStage("toss");
    } catch (err: any) {
      setError(err?.message || "Player pool registration failed");
    } finally { setLoading(false); }
  };

  const handleToss = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api.recordToss({
        match_id: matchId,
        toss_winner: tossWinner,
        toss_decision: tossDecision,
        statement: `${tossWinner} won the toss and elected to ${tossDecision}.`,
      });
      setSuccess("Toss recorded at TOSS_RECORDED (user-attested).");
      setStage("xi");
    } catch (err: any) {
      setError(err?.message || "Toss recording failed");
    } finally { setLoading(false); }
  };

  const handleXI = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api.confirmXI({
        match_id: matchId,
        home_xi: homeXI,
        away_xi: awayXI,
      });
      setSuccess("Confirmed XI recorded at XI_CONFIRMED. Intelligence generated.");
      setStage("lifecycle");
    } catch (err: any) {
      setError(err?.message || "XI confirmation failed");
    } finally { setLoading(false); }
  };

  const loadLifecycle = async () => {
    try {
      const data = await api.lifecycle(matchId);
      setSuccess(`Lifecycle: ${data.lifecycle_state}`);
    } catch (err: any) {
      setError(err?.message || "Failed to load lifecycle");
    }
  };

  useEffect(() => {
    if (stage === "lifecycle") loadLifecycle();
  }, [stage, matchId]);

  const stageLabel: Record<string, string> = {
    register: "1 · Register Fixture",
    pool: "2 · Player Pool",
    toss: "3 · Toss Decision",
    xi: "4 · Confirmed XI",
    lifecycle: "5 · Lifecycle & Intelligence",
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-black text-white tracking-tight">Match Preparation Studio</h2>
          <p className="text-sm text-slate-400">
            Register a fixture, supply the real player pool, record the toss and confirm the 22-player XI. All data is operator-supplied and unverified.
          </p>
        </div>
        {!user?.sub && <div className="text-xs text-rose-400 font-mono">Not authenticated</div>}
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-rose-400 text-sm flex items-center gap-2">
          <AlertTriangle size={16} /> {error}
        </div>
      )}
      {success && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-emerald-400 text-sm flex items-center gap-2">
          <CheckCircle2 size={16} /> {success}
        </div>
      )}

      {/* Progress steps */}
      <div className="flex items-center gap-1 text-[10px] font-mono text-slate-500 uppercase tracking-wider mb-2">
        {["register", "pool", "toss", "xi", "lifecycle"].map((s) => (
          <span
            key={s}
            className={`flex items-center gap-1 px-2 py-1 rounded border ${
              stage === s
                ? "bg-cyan-500 text-slate-950 font-bold border-cyan-500"
                : "border-slate-700 text-slate-500"
            }`}
          >
            {stageLabel[s]}
          </span>
        ))}
      </div>

      {/* Stage: Register */}
      {stage === "register" && (
        <div className="rounded-xl border border-white/10 bg-slate-800/40 p-6">
          <h3 className="text-sm font-bold text-white mb-4 uppercase tracking-wider">1 · Register Fixture (DISCOVERED)</h3>
          <form onSubmit={handleRegister} className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Match ID</label>
              <input
                required value={matchId} onChange={(e) => setMatchId(e.target.value)}
                className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" placeholder="e.g. ind_vs_wi_2nd_odi"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Competition</label>
              <input required value={reg.competition} onChange={(e) => setReg({ ...reg, competition: e.target.value })} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" placeholder="e.g. India vs West Indies ODI" />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Format</label>
              <select required value={reg.format} onChange={(e) => setReg({ ...reg, format: e.target.value })} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white">
                <option>T20</option><option>ODI</option><option>T10</option><option>Test</option>
              </select>
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Match date (ISO)</label>
              <input required type="date" value={reg.match_date} onChange={(e) => setReg({ ...reg, match_date: e.target.value })} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Home team</label>
              <input required value={reg.home_team} onChange={(e) => setReg({ ...reg, home_team: e.target.value })} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Away team</label>
              <input required value={reg.away_team} onChange={(e) => setReg({ ...reg, away_team: e.target.value })} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Venue</label>
              <input required value={reg.venue} onChange={(e) => setReg({ ...reg, venue: e.target.value })} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Venue city</label>
              <input value={reg.venue_city} onChange={(e) => setReg({ ...reg, venue_city: e.target.value })} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" />
            </div>
            <div className="md:col-span-2">
              <button type="submit" disabled={loading} className="px-5 py-3 rounded-xl bg-emerald-500 text-slate-950 font-black text-sm flex items-center gap-2 hover:bg-emerald-400 transition disabled:opacity-50">
                <Play size={16} /> Register Fixture
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Stage: Player Pool */}
      {stage === "pool" && (
        <div className="rounded-xl border border-white/10 bg-slate-800/40 p-6">
          <h3 className="text-sm font-bold text-white mb-4 uppercase tracking-wider">2 · Player Pool (PLAYER_POOL_AVAILABLE)</h3>
          <p className="text-xs text-slate-400 mb-4">Supply the actual 22-player pool. Credits, roles and ownership are operator-supplied and unverified.</p>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-white/10">
                  {["#", "Player ID", "Name", "Team", "Role", "Credits", "Batting Style", "Order", "Expected Overs", "Ownership %", ""].map((h) => (
                    <th key={h} className="pb-2 text-slate-400 font-mono uppercase tracking-wider">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {players.map((p, i) => (
                  <tr key={i} className="border-b border-white/5">
                    <td className="py-2 text-slate-400 font-mono">{i + 1}</td>
                    <td className="py-2"><input required value={p.id} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], id: e.target.value }; setPlayers(np); }} className="bg-transparent border-none text-white w-full" /></td>
                    <td className="py-2"><input required value={p.name} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], name: e.target.value }; setPlayers(np); }} className="bg-transparent border-none text-white w-full" /></td>
                    <td className="py-2"><input required value={p.team} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], team: e.target.value }; setPlayers(np); }} className="bg-transparent border-none text-white w-full" /></td>
                    <td className="py-2"><select required value={p.role} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], role: e.target.value }; setPlayers(np); }} className="bg-transparent border-none text-white w-full">{ROLES.map(r => <option key={r.id} value={r.id}>{r.label}</option>)}</select></td>
                    <td className="py-2"><input required type="number" value={p.credits} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], credits: parseFloat(e.target.value) || 0 }; setPlayers(np); }} className="bg-transparent border-none text-white w-full" /></td>
                    <td className="py-2"><input required value={p.batting_style} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], batting_style: e.target.value }; setPlayers(np); }} className="bg-transparent border-none text-white w-full" /></td>
                    <td className="py-2"><input required type="number" value={p.batting_order_projected} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], batting_order_projected: parseInt(e.target.value) || 1 }; setPlayers(np); }} className="bg-transparent border-none text-white w-full" /></td>
                    <td className="py-2"><input type="number" step="0.1" value={p.expected_overs} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], expected_overs: parseFloat(e.target.value) || 0 }; setPlayers(np); }} className="bg-transparent border-none text-white w-full" /></td>
                    <td className="py-2"><input type="number" step="0.1" value={p.projected_ownership ?? ""} onChange={(e) => { const np = [...players]; np[i] = { ...np[i], projected_ownership: parseFloat(e.target.value) || undefined }; setPlayers(np); }} className="bg-transparent border-none text-white w-full" placeholder="optional" /></td>
                    <td className="py-2"><button type="button" onClick={() => setPlayers(players.filter((_, ix) => ix !== i))} className="text-rose-400 hover:text-rose-300">×</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 flex flex-col md:flex-row md:items-center gap-4">
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Fantasy credit budget</label>
              <input required type="number" value={fantasyCredits} onChange={(e) => setFantasyCredits(parseFloat(e.target.value) || 100)} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" />
            </div>
            <button type="button" onClick={addPlayer} className="px-4 py-2 rounded-xl border border-cyan-500 text-cyan-400 text-xs font-mono hover:bg-cyan-500/10 transition">
              <Plus size={14} /> Add Player
            </button>
            <button type="button" onClick={(e) => { e.preventDefault(); handlePool(e); }} disabled={loading} className="px-5 py-3 rounded-xl bg-emerald-500 text-slate-950 font-black text-sm disabled:opacity-50">
              <Play size={16} /> Register Player Pool
            </button>
          </div>
        </div>
      )}

      {/* Stage: Toss */}
      {stage === "toss" && (
        <div className="rounded-xl border border-white/10 bg-slate-800/40 p-6">
          <h3 className="text-sm font-bold text-white mb-4 uppercase tracking-wider">3 · Toss Decision (TOSS_RECORDED)</h3>
          <p className="text-xs text-slate-400 mb-4">User-attested toss evidence. Not provider-verified.</p>
          <form onSubmit={handleToss} className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Toss winner</label>
              <input required value={tossWinner} onChange={(e) => setTossWinner(e.target.value)} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" />
            </div>
            <div className="flex flex-col gap-1">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Decision</label>
              <select required value={tossDecision} onChange={(e) => setTossDecision(e.target.value)} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white">
                <option value="bat">Bat first</option>
                <option value="bowl">Bowl first</option>
              </select>
            </div>
            <div className="md:col-span-2">
              <button type="submit" disabled={loading} className="px-5 py-3 rounded-xl bg-emerald-500 text-slate-950 font-black text-sm disabled:opacity-50">
                <Clock size={16} /> Record Toss
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Stage: XI */}
      {stage === "xi" && (
        <div className="rounded-xl border border-white/10 bg-slate-800/40 p-6">
          <h3 className="text-sm font-bold text-white mb-4 uppercase tracking-wider">4 · Confirmed XI (XI_CONFIRMED)</h3>
          <p className="text-xs text-slate-400 mb-4">Exactly 11 players per side from the registered pool. Unconfirmed players are excluded from eligibility.</p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="flex flex-col gap-2">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Home XI (11 player IDs)</label>
              <div className="space-y-1">
                {homeXI.map((pid, i) => (
                  <input key={i} value={pid} onChange={(e) => { const n = [...homeXI]; n[i] = e.target.value; setHomeXI(n); }} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white text-sm" placeholder={`Player ${i + 1} ID`} />
                ))}
                {homeXI.length < 11 && (
                  <button type="button" onClick={() => setHomeXI([...homeXI, ""])} className="text-xs text-cyan-400 hover:text-cyan-300">+ Add player</button>
                )}
              </div>
            </div>
            <div className="flex flex-col gap-2">
              <label className="text-[10px] font-mono text-slate-400 uppercase">Away XI (11 player IDs)</label>
              <div className="space-y-1">
                {awayXI.map((pid, i) => (
                  <input key={i} value={pid} onChange={(e) => { const n = [...awayXI]; n[i] = e.target.value; setAwayXI(n); }} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white text-sm" placeholder={`Player ${i + 1} ID`} />
                ))}
                {awayXI.length < 11 && (
                  <button type="button" onClick={() => setAwayXI([...awayXI, ""])} className="text-xs text-cyan-400 hover:text-cyan-300">+ Add player</button>
                )}
              </div>
            </div>
            <button type="button" onClick={(e) => { e.preventDefault(); handleXI(e); }} disabled={loading} className="mt-4 px-5 py-3 rounded-xl bg-emerald-500 text-slate-950 font-black text-sm disabled:opacity-50">
              <RotateCcw size={16} /> Confirm XI & Generate Intelligence
            </button>
          </div>
        </div>
      )}

      {/* Stage: Lifecycle */}
      {stage === "lifecycle" && (
        <div className="rounded-xl border border-white/10 bg-slate-800/40 p-6">
          <h3 className="text-sm font-bold text-white mb-4 uppercase tracking-wider">5 · Lifecycle & Intelligence</h3>
          <div className="mb-4">
            <label className="text-[10px] font-mono text-slate-400 uppercase">Match ID</label>
            <input value={matchId} onChange={(e) => setMatchId(e.target.value)} className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-600 text-white" />
            <button type="button" onClick={loadLifecycle} className="mt-2 px-3 py-2 rounded-xl border border-white/10 text-white text-xs hover:bg-white/10 transition">
              <RotateCcw size={14} /> Refresh Lifecycle
            </button>
          </div>
          <ShieldAlert size={16} className="text-cyan-400 mr-2" />
          <span className="text-sm text-slate-300">All match data is operator-supplied and unverified. Intelligence is generated from the local Cricsheet DuckDB archive; no synthetic tracking data is manufactured.</span>
        </div>
      )}
    </div>
  );
}
