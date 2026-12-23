"""Chronological six-component player representations, isolated by format.

The representation is empirical and shrunk, not a neural embedding. Every
numeric estimate is derived from matches strictly before ``as_of``; style is a
source-labelled attribute and unknown otherwise.
"""
from collections import defaultdict
from datetime import date
import hashlib
import json
import math
import re

SCHEMA = "disha.player-representation.v1"
FORMATS = {
    "TEST": ("Test", 90, 6), "ODI": ("ODI", 50, 6),
    "T20": ("T20", 20, 6), "IT20": ("T20", 20, 6),
    "T10": ("T10", 10, 6), "HUNDRED": ("Hundred", 20, 5),
}
STATS = ("runs", "balls_faced", "dismissals", "fours", "sixes",
         "wickets", "legal_balls_bowled", "conceded")


def normalize_format(value):
    fmt = value.upper()
    if fmt not in FORMATS:
        raise ValueError("Unsupported cricket format")
    return "T20" if fmt == "IT20" else fmt


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("Source archive SHA-256 required")
    return value


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _zero():
    return {key: 0 for key in STATS}


def canonical(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _rate(total, observations, prior, strength):
    return (total + strength * prior) / (observations + strength) if observations + strength else prior


def _batting_summary(row, prior):
    balls = row["balls_faced"]
    return {
        "runs_per_ball": _rate(row["runs"], balls, prior["runs_per_ball"], 24),
        "dismissal_resistance": 1 - _rate(row["dismissals"], balls, prior["dismissal_rate"], 40),
        "boundary_rate": _rate(row["fours"] + row["sixes"], balls, prior["boundary_rate"], 40),
        "balls_faced": balls,
    }


def _summary(rows, priors, batting_entry=False):
    totals = _zero()
    for row in rows:
        for key in STATS:
            totals[key] += row[key]
    batting = _batting_summary(totals, priors)
    balls = totals["legal_balls_bowled"]
    return {
        "ability": {
            **batting,
            "wickets_per_ball": _rate(totals["wickets"], balls, priors["wicket_rate"], 60),
            "conceded_per_ball": _rate(totals["conceded"], balls, priors["runs_per_ball"], 24),
            "legal_balls_bowled": balls,
        },
        "tactical_opportunity": {
            "mean_batting_entry": (sum(row["batting_entry"] for row in rows if row["batting_entry"] is not None)
                                    / sum(row["batting_entry"] is not None for row in rows)
                                    if batting_entry and any(row["batting_entry"] is not None for row in rows) else None),
            "mean_balls_faced": totals["balls_faced"] / len(rows) if rows else None,
            "mean_legal_balls_bowled": balls / len(rows) if rows else None,
        },
        "matches": len(rows),
        "observations": totals["balls_faced"] + totals["legal_balls_bowled"],
        "source": "OBSERVED_PRIOR_MATCHES" if rows else "FORMAT_POPULATION_PRIOR_NO_PLAYER_OBSERVATIONS",
    }


def fit_player_registry(observations, *, format_name, as_of, archive_sha256, styles=None,
                        strength=5.0):
    """Fit representations from normalized player-match observations.

    Each row requires ``player_id``, ``date`` (ISO), ``match_id``, ``team``,
    ``opposition``, ``venue`` and optional numeric fields from ``STATS`` plus
    ``batting_entry``. Technical style is read from ``styles[player_id]`` and is
    never inferred from scorecards. Population priors are fitted only from
    eligible same-format, strictly earlier rows, then shrunk by ``strength``
    pseudo-matches for cold-start predictions.
    """
    fmt = normalize_format(format_name)
    cutoff = date.fromisoformat(as_of)
    _sha(archive_sha256)
    if not isinstance(strength, (int, float)) or isinstance(strength, bool) or not math.isfinite(strength) or strength <= 0:
        raise ValueError("Shrinkage strength must be finite and positive")
    rows = []
    seen = set()
    for raw in observations:
        if not isinstance(raw, dict):
            raise ValueError("Player-match observation must be a mapping")
        required = {"player_id", "date", "match_id", "team", "opposition", "venue"}
        if not required <= set(raw):
            raise ValueError("Incomplete player-match identity")
        player = raw["player_id"]
        if not isinstance(player, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", player):
            raise ValueError("Invalid canonical player ID")
        match_date = date.fromisoformat(raw["date"])
        if match_date >= cutoff:
            continue
        identity = (raw["match_id"], player)
        if identity in seen:
            raise ValueError("Duplicate player-match observation")
        seen.add(identity)
        if not all(isinstance(raw[key], str) and raw[key].strip() for key in ("match_id", "team", "opposition", "venue")):
            raise ValueError("Match, team, opposition and venue are required")
        row = {key: raw.get(key, 0) for key in STATS}
        for key, value in row.items():
            _number(value, key)
            if value < 0 or int(value) != value:
                raise ValueError(f"{key} must be a nonnegative integer")
        if row["dismissals"] > row["balls_faced"] or row["fours"] + row["sixes"] > row["balls_faced"]:
            raise ValueError("Invalid batting event counts")
        if row["wickets"] > row["legal_balls_bowled"]:
            raise ValueError("Invalid bowling event counts")
        entry = raw.get("batting_entry")
        if entry is not None and (type(entry) is not int or not 1 <= entry <= 11):
            raise ValueError("Batting entry must be 1-11")
        rows.append({**raw, **row, "batting_entry": entry, "_date": match_date})
    rows.sort(key=lambda row: (row["_date"], row["match_id"], row["player_id"]))

    totals = _zero()
    for row in rows:
        for key in STATS:
            totals[key] += row[key]
    observation_count = len(rows)
    priors = {
        "runs_per_ball": totals["runs"] / totals["balls_faced"] if totals["balls_faced"] else 1.0,
        "dismissal_rate": totals["dismissals"] / totals["balls_faced"] if totals["balls_faced"] else 0.03,
        "boundary_rate": (totals["fours"] + totals["sixes"]) / totals["balls_faced"] if totals["balls_faced"] else 0.1,
        "wicket_rate": totals["wickets"] / totals["legal_balls_bowled"] if totals["legal_balls_bowled"] else 0.02,
    }
    population = _summary([], priors)
    if observation_count:
        weighted = _zero()
        for key in STATS:
            weighted[key] = totals[key] + strength * (totals[key] / observation_count)
        population = _summary([weighted], priors)
        population["source"] = "SHRUNK_FORMAT_POPULATION_PRIOR"
        population["prior_observations"] = observation_count

    by_player = defaultdict(list)
    for row in rows:
        by_player[row["player_id"]].append(row)
    players = {}
    for player in sorted(set(by_player) | set(styles or {})):
        history = by_player[player]
        career = _summary(history, priors, batting_entry=True)
        recent = _summary(history[-5:], priors)
        venues = {venue: _summary([r for r in history if r["venue"] == venue], priors)
                  for venue in sorted({r["venue"] for r in history})}
        opponents = {opp: _summary([r for r in history if r["opposition"] == opp], priors)
                     for opp in sorted({r["opposition"] for r in history})}
        recent = {
            "matches": recent["matches"],
            "runs": sum(r["runs"] for r in history[-5:]),
            "balls_faced": sum(r["balls_faced"] for r in history[-5:]),
            "runs_per_ball": recent["ability"]["runs_per_ball"],
            "last_match_date": history[-1]["date"] if history else None,
        }
        style = (styles or {}).get(player, {})
        representation = {
            "schema": SCHEMA, "player_id": player, "format": fmt, "as_of": as_of,
            "source_archive_sha256": archive_sha256,
            "ability": career["ability"], "recent_form": recent,
            "technical_style": {
                "batting_hand": style.get("batting_hand"),
                "bowling_style": style.get("bowling_style"),
                "source": style.get("source"),
                "unknown": not bool(style.get("batting_hand") or style.get("bowling_style")),
            },
            "tactical_opportunity": career["tactical_opportunity"],
            "venue_compatibility": venues,
            "opposition_matchup": opponents,
            "coverage": {"matches": len(history), "source": career["source"]},
        }
        representation["representation_id"] = hashlib.sha256(canonical(representation).encode()).hexdigest()
        players[player] = representation
    registry = {
        "schema": SCHEMA, "format": fmt, "as_of": as_of,
        "source_archive_sha256": archive_sha256, "eligible_observations": observation_count,
        "population_prior": population, "players": players,
    }
    registry["registry_id"] = hashlib.sha256(canonical(registry).encode()).hexdigest()
    return registry


def observations_from_matches(matches, *, format_name):
    """Normalize Cricsheet matches into one row per observed player innings.

    Identity mapping uses ``info.registry.people``. Only players who actually
    bat or bowl receive observations; named squad members who never participate
    are not assigned fabricated opportunities. Multi-day match dates collapse
    to the final date and must be filtered by the registry's later cutoff.
    """
    fmt = normalize_format(format_name)
    _, overs, balls_per_over = FORMATS[fmt]
    rows = []
    for match in matches:
        info = match.get("info", {})
        match_type = info.get("match_type")
        if normalize_format(match_type) != fmt:
            continue
        if info.get("overs") != overs or info.get("balls_per_over") != balls_per_over:
            continue
        if not info.get("dates"):
            raise ValueError("Match date required")
        match_date = max(date.fromisoformat(value) for value in info["dates"]).isoformat()
        registry = info.get("registry", {}).get("people", {})
        if not registry:
            raise ValueError("Canonical Cricsheet people registry required")
        match_id = match.get("match_id") or info.get("match_id")
        if not match_id:
            raise ValueError("Match ID required")
        teams = info.get("teams", [])
        if len(teams) != 2:
            raise ValueError("Exactly two teams required")
        accum = {}
        for innings in match.get("innings", []):
            if innings.get("super_over"):
                continue
            batting_team = innings.get("team")
            if batting_team not in teams:
                raise ValueError("Unknown innings team")
            opposition = next(team for team in teams if team != batting_team)
            position = 0
            seen_batters = set()
            for over in innings.get("overs", []):
                for delivery in over.get("deliveries", []):
                    batter, bowler = delivery.get("batter"), delivery.get("bowler")
                    if batter not in registry or bowler not in registry:
                        raise ValueError("Delivery identity missing from people registry")
                    batter, bowler = registry[batter], registry[bowler]
                    extras = delivery.get("extras", {})
                    runs = delivery.get("runs", {})
                    if batter not in seen_batters:
                        position += 1
                        seen_batters.add(batter)
                    br = accum.setdefault((batting_team, batter), {
                        "player_id": batter, "team": batting_team,
                        "opposition": opposition, "venue": info.get("venue", ""),
                        "batting_entry": position, **_zero(),
                    })
                    br["runs"] += runs.get("batter", 0)
                    br["balls_faced"] += int("wides" not in extras)
                    br["fours"] += int(runs.get("batter") == 4 and not runs.get("non_boundary", False))
                    br["sixes"] += int(runs.get("batter") == 6 and not runs.get("non_boundary", False))
                    for wicket in delivery.get("wickets", []):
                        if registry.get(wicket.get("player_out")) == batter and wicket.get("kind") not in ("retired hurt", "retired not out"):
                            br["dismissals"] += 1
                    bowling_team = opposition
                    bw = accum.setdefault((bowling_team, bowler), {
                        "player_id": bowler, "team": bowling_team,
                        "opposition": batting_team, "venue": info.get("venue", ""),
                        "batting_entry": None, **_zero(),
                    })
                    bw["legal_balls_bowled"] += int(not extras.get("wides") and not extras.get("noballs"))
                    bw["conceded"] += runs.get("total", 0) - sum(extras.get(key, 0) for key in ("byes", "legbyes", "penalty"))
                    for wicket in delivery.get("wickets", []):
                        if wicket.get("kind") in ("bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"):
                            bw["wickets"] += 1
        for (_, _), row in sorted(accum.items()):
            rows.append({"match_id": match_id, "date": match_date, **row})
    return rows


__all__ = ["fit_player_registry", "normalize_format", "observations_from_matches", "SCHEMA", "STATS"]
