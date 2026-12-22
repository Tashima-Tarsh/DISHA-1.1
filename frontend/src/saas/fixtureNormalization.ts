import type { Json } from "./types";

export function teamsFromDetail(detail: Json): Array<{ team: string; players: any[] }> {
  const value = detail.playing_xi;
  if (!value || typeof value !== "object" || Array.isArray(value)) return [];
  if (Array.isArray(value.teamPlayers)) return value.teamPlayers.filter((team: Json) => team.type === "PLAYING").map((team: Json) => ({
    team: team.team.longName || team.team.name,
    players: (team.players || []).map((entry: Json) => ({ id: String(entry.player.id), name: entry.player.longName || entry.player.name, canonical_id: entry.player.canonical_id || null, role: entry.player.role || null })),
  }));
  return Object.entries(value).filter(([key, players]) => Array.isArray(players) && !["SQUAD", "BENCH", "RESERVES", "TWENTY20", "T20", "ODI"].includes(key.toUpperCase())).map(([team, entries]) => ({
    team, players: (entries as any[]).map(p => ({ id: String(p.id), name: p.name || p.longName, canonical_id: p.canonical_id || null, role: p.role === "ALL" ? "AR" : p.role || null })),
  }));
}
