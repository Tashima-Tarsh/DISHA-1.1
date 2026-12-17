"""Men's BBL only: immutable Cricsheet ingestion and observed intelligence.

Competition and gender are checked on every source scorecard. Raw rows are not
rewritten. Pitch, weather, boundary dimensions and bowler styles are never
inferred from ball-by-ball outcomes.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import hashlib
import io
import json
from pathlib import Path
import statistics
import zipfile

from .delivery import CREDITED, format_phase
from ..historical_replay import replay_match
from ..official_scoring import RULE_VERSION
from .warehouse import CricketEvidenceWarehouse

COMPETITION = "Big Bash League"
SOURCE = "https://cricsheet.org/downloads/bbl_male_json.zip"
LICENSE = "Open Data Commons Attribution License 1.0; source attribution and notices retained"
NOT_VERIFIED = "NOT VERIFIED"


def sha(value):
    return hashlib.sha256(value).hexdigest()


def blank():
    return {"batting": Counter({"deliveries": 0, "legal_balls": 0, "runs": 0, "dismissals": 0,
                                "dots": 0, "fours": 0, "sixes": 0}),
            "bowling": Counter({"deliveries": 0, "legal_balls": 0, "conceded": 0, "wickets": 0}),
            "fielding": Counter({"catches": 0, "stumpings": 0, "run_outs": 0})}


def match_blank():
    return {"batting": Counter(), "bowling": Counter(), "fielding": Counter()}


def rate(numerator, denominator, multiplier=1):
    return numerator / denominator * multiplier if denominator else None


def distribution(values):
    return {"n": len(values), "mean": statistics.mean(values) if values else None,
            "median": statistics.median(values) if values else None,
            "min": min(values) if values else None, "max": max(values) if values else None,
            "values": sorted(values)}


def registers(people_csv, venues_csv, used_players, used_venues):
    people = {row["identifier"]: row for row in csv.DictReader(io.StringIO(people_csv.decode("utf-8-sig")))
              if row["identifier"] in used_players}
    venues = {row["identifier"]: row for row in csv.DictReader(io.StringIO(venues_csv.decode("utf-8-sig")))
              if row["identifier"] in used_venues}
    return people, venues


def delivery_facts(row):
    runs = row["runs"]
    extras = row.get("extras", {})
    legal = not (extras.get("wides") or extras.get("noballs"))
    conceded = runs["total"] - extras.get("byes", 0) - extras.get("legbyes", 0) - extras.get("penalty", 0)
    if runs["total"] != runs["batter"] + sum(extras.values()):
        raise ValueError("Delivery total does not equal batter runs and extras")
    return runs, extras, legal, conceded


def add_batting(stats, row, registry, facts):
    runs, extras, legal, _ = facts
    stats["deliveries"] += 1
    stats["legal_balls"] += "wides" not in extras
    stats["runs"] += runs["batter"]
    stats["dots"] += runs["batter"] == 0 and not extras
    stats["fours"] += runs["batter"] == 4 and not runs.get("non_boundary", False)
    stats["sixes"] += runs["batter"] == 6 and not runs.get("non_boundary", False)
    stats["dismissals"] += any(w.get("player_out") == row["batter"] and w.get("kind") in CREDITED | {"run out"}
                               for w in row.get("wickets", []))


def add_bowling(stats, row, registry, facts):
    _, _, legal, conceded = facts
    stats["deliveries"] += 1
    stats["legal_balls"] += legal
    stats["conceded"] += conceded
    stats["wickets"] += sum(w.get("kind") in CREDITED for w in row.get("wickets", []))


def add_fielding(stats, row, registry):
    for wicket in row.get("wickets", []):
        if wicket.get("player_out") not in registry:
            raise ValueError("Unregistered dismissed player")
        kind = wicket.get("kind")
        fielders = wicket.get("fielders", [])
        if kind == "caught and bowled" and not fielders:
            fielders = [{"name": row["bowler"]}]
        for fielder in fielders:
            pid = registry.get(fielder.get("name"))
            if not pid:
                raise ValueError("Unregistered credited fielder")
            if kind in ("caught", "caught and bowled"):
                stats["catches"] += 1
            elif kind == "stumped":
                stats["stumpings"] += 1
            elif kind == "run out":
                stats["run_outs"] += 1


def process_match(match_id, raw):
    """Validate one source scorecard without changing its original content."""
    doc = json.loads(raw)
    info = doc.get("info", {})
    if (info.get("event", {}).get("name") != COMPETITION or info.get("gender") != "male"
            or info.get("match_type") != "T20"):
        raise ValueError("Not a men's Big Bash League T20 scorecard")
    registry = info.get("registry", {}).get("people", {})
    if not registry:
        raise ValueError("Missing canonical player registry")
    for team, names in info.get("players", {}).items():
        for name in names:
            if name not in registry:
                raise ValueError("Source-listed player lacks registry identity")
    venue = info.get("venue")
    if not venue:
        raise ValueError("Missing venue")
    summary = []
    for index, innings in enumerate(doc.get("innings", []), 1):
        total = Counter()
        dismissal_types = Counter()
        for over in innings.get("overs", []):
            for row in over.get("deliveries", []):
                facts = delivery_facts(row)
                if row.get("batter") not in registry or row.get("bowler") not in registry or row.get("non_striker") not in registry:
                    raise ValueError("Unregistered delivery participant")
                total["deliveries"] += 1
                total["legal_balls"] += facts[2]
                total["runs"] += row["runs"]["total"]
                for wicket in row.get("wickets", []):
                    total["wickets"] += wicket.get("kind") not in ("retired hurt", "retired not out")
                    dismissal_types[wicket.get("kind")] += 1
        summary.append({"innings": index, "team": innings.get("team"), "super_over": bool(innings.get("super_over")),
                        "totals": dict(total), "dismissal_types": dict(dismissal_types), "target": innings.get("target")})
    replay = replay_match(doc)
    return {"document": doc, "registry": registry, "venue": venue,
            "venue_id": info.get("registry", {}).get("venues", {}).get(venue),
            "season": str(info.get("season")), "date": max(info["dates"]),
            "squads": {team: [registry[name] for name in names] for team, names in info.get("players", {}).items()},
            "innings": summary, "replay": replay}


def build_archive(zip_path, people_csv, venues_csv, *, retrieved_at=None):
    """Build complete BBL aggregates and the existing canonical warehouse."""
    players = defaultdict(lambda: {"batting": Counter(), "bowling": Counter(), "fielding": Counter(), "matches": 0, "dismissal_types": Counter()})
    player_phase = defaultdict(lambda: defaultdict(blank))
    player_venue = defaultdict(lambda: defaultdict(blank))
    player_matches = defaultdict(list)
    matchups = defaultdict(Counter)
    venues = defaultdict(lambda: {"matches": 0, "first": [], "second": [], "decided": 0, "chasing_wins": 0,
                                  "bat_first_wins": 0, "ties": 0, "no_result": 0,
                                  "seasons": defaultdict(lambda: {"matches": 0, "first": [], "second": []}),
                                  "phases": defaultdict(Counter)})
    matches, failures, unsupported = [], [], Counter()
    seen, used_players, used_venues = set(), set(), set()
    raw_records = []
    with zipfile.ZipFile(zip_path) as archive:
        json_names = sorted(name for name in archive.namelist() if name.endswith(".json"))
        for name in json_names:
            match_id = Path(name).stem
            raw = archive.read(name)
            if match_id in seen:
                raise ValueError("Duplicate BBL match identifier")
            seen.add(match_id)
            try:
                parsed = process_match(match_id, raw)
            except ValueError as exc:
                if "Bowler-credited dismissal on a free hit" not in str(exc):
                    raise ValueError("BBL scope/validation failure for " + match_id + ": " + str(exc)) from exc
                failures.append({"match_id": match_id, "source_sha256": sha(raw),
                                 "reason": "SOURCE_FREE_HIT_DISMISSAL_CONFLICT",
                                 "action": "EXCLUDED_FROM_DERIVED_EVIDENCE_RAW_SOURCE_RETAINED"})
                continue
            doc, info, registry = parsed["document"], parsed["document"]["info"], parsed["registry"]
            season, venue = parsed["season"], parsed["venue"]
            used_players.update(registry.values())
            if parsed["venue_id"]:
                used_venues.add(parsed["venue_id"])
            venue_stats = venues[venue]
            venue_stats["matches"] += 1
            venue_stats["seasons"][season]["matches"] += 1
            normal = [row for row in parsed["innings"] if not row["super_over"]]
            if not normal:
                raise ValueError("Match has no regulation innings")
            venue_stats["first"].append(normal[0]["totals"]["runs"])
            venue_stats["seasons"][season]["first"].append(normal[0]["totals"]["runs"])
            if len(normal) > 1:
                venue_stats["second"].append(normal[1]["totals"]["runs"])
                venue_stats["seasons"][season]["second"].append(normal[1]["totals"]["runs"])
            outcome = info.get("outcome", {})
            if outcome.get("winner"):
                venue_stats["decided"] += 1
                if len(normal) > 1 and outcome["winner"] == normal[1]["team"]:
                    venue_stats["chasing_wins"] += 1
                else:
                    venue_stats["bat_first_wins"] += 1
            elif outcome.get("result") == "tie":
                venue_stats["ties"] += 1
            else:
                venue_stats["no_result"] += 1
            unsupported.update(parsed["replay"].get("unsupported_events", []))
            fantasy = parsed["replay"].get("fantasy_points") or {}
            for team, ids in parsed["squads"].items():
                for pid in ids:
                    players[pid]["matches"] += 1
                    player_matches[pid].append({"match_id": match_id, "date": parsed["date"], "season": season, "team": team,
                                                "venue": venue, "fantasy_points": fantasy.get(pid),
                                                "squad_evidence": "SOURCE_LISTED_NOT_CONFIRMED_XI"})
            for index, innings in enumerate(doc["innings"]):
                super_over = bool(innings.get("super_over"))
                for over in innings.get("overs", []):
                    phase = format_phase(over["over"], "T20")
                    for sequence, row in enumerate(over.get("deliveries", []), 1):
                        facts = delivery_facts(row)
                        batter, bowler = registry[row["batter"]], registry[row["bowler"]]
                        for pid, role, function in ((batter, "batting", add_batting), (bowler, "bowling", add_bowling)):
                            function(players[pid][role], row, registry, facts)
                            function(player_phase[pid][phase][role], row, registry, facts)
                            function(player_venue[pid][venue][role], row, registry, facts)
                        if not super_over:
                            phase_stats = venue_stats["phases"][phase]
                            phase_stats["runs"] += row["runs"]["total"]
                            phase_stats["conceded"] += facts[3]
                            phase_stats["deliveries"] += 1
                            phase_stats["legal_balls"] += facts[2]
                            phase_stats["wickets"] += sum(w.get("kind") not in ("retired hurt", "retired not out") for w in row.get("wickets", []))
                        for wicket in row.get("wickets", []):
                            kind = wicket.get("kind")
                            players[batter]["dismissal_types"][kind] += wicket.get("player_out") == row["batter"]
                            if wicket.get("player_out") == row["batter"]:
                                matchups[(batter, bowler)]["dismissals"] += 1
                            for fielder in wicket.get("fielders", []):
                                pid = registry[fielder["name"]]
                                if kind in ("caught", "caught and bowled"):
                                    players[pid]["fielding"]["catches"] += 1
                                elif kind == "stumped":
                                    players[pid]["fielding"]["stumpings"] += 1
                                elif kind == "run out":
                                    players[pid]["fielding"]["run_outs"] += 1
                                if pid not in {pid for ids in parsed["squads"].values() for pid in ids}:
                                    player_matches[pid].append({"match_id": match_id, "date": parsed["date"], "season": season,
                                        "venue": venue, "squad_evidence": "OBSERVED_FIELDING_NOT_SOURCE_LISTED_XI",
                                        "substitute": bool(fielder.get("substitute")), "dismissal_kind": kind})
                            if kind == "caught and bowled" and not wicket.get("fielders"):
                                players[bowler]["fielding"]["catches"] += 1
                        matchups[(batter, bowler)]["deliveries"] += 1
                        matchups[(batter, bowler)]["runs"] += row["runs"]["batter"]
                        raw_records.append({"match_id": match_id, "season": season, "date": parsed["date"], "venue": venue,
                                            "innings": index + 1, "super_over": super_over, "over": over["over"], "ball_sequence": sequence,
                                            "actual_delivery": row.get("actual_delivery"), "batter": row["batter"], "bowler": row["bowler"],
                                            "non_striker": row.get("non_striker"), "batter_id": batter, "bowler_id": bowler,
                                            "runs": row["runs"], "extras": row.get("extras", {}), "wickets": row.get("wickets", []),
                                            "powerplay": phase, "source_sha256": sha(raw)})
            matches.append({"match_id": match_id, "sha256": sha(raw), "season": season, "date": parsed["date"],
                            "venue": venue, "venue_id": parsed["venue_id"], "teams": info["teams"], "toss": info.get("toss"),
                            "outcome": outcome, "squads": parsed["squads"], "squad_evidence": "SOURCE_LISTED_NOT_CONFIRMED_XI",
                            "overs": info.get("overs"), "balls_per_over": info.get("balls_per_over"),
                            "city": info.get("city"), "powerplays": info.get("powerplays"),
                            "innings": parsed["innings"], "source": SOURCE})
    people, venue_register = registers(people_csv, venues_csv, used_players, used_venues)
    players_out = {}
    for pid, stats in players.items():
        history = sorted(player_matches[pid], key=lambda row: (row["date"], row["match_id"]))
        batting, bowling = stats["batting"], stats["bowling"]
        players_out[pid] = {"identity": people.get(pid), "identity_status": "CRICSHEET_REGISTRY_ID" if pid in people else "REGISTER_ROW_MISSING",
                            "matches": stats["matches"], "observed_appearances": len(history), "last_match_date": history[-1]["date"] if history else None,
                            "batting": {"balls_faced": batting["legal_balls"], "runs": batting["runs"], "dismissals": batting["dismissals"],
                                        "strike_rate": rate(batting["runs"], batting["legal_balls"], 100), "average": rate(batting["runs"], batting["dismissals"]),
                                        "fours": batting["fours"], "sixes": batting["sixes"], "dots": batting["dots"]},
                            "bowling": {"legal_balls": bowling["legal_balls"], "conceded": bowling["conceded"], "wickets": bowling["wickets"],
                                        "economy": rate(bowling["conceded"], bowling["legal_balls"], 6)},
                            "fielding": dict(stats["fielding"]),
                            "phase": {phase: {"batting": {"balls_faced": row["batting"]["legal_balls"], "runs": row["batting"]["runs"],
                                                         "strike_rate": rate(row["batting"]["runs"], row["batting"]["legal_balls"], 100)},
                                              "bowling": {"legal_balls": row["bowling"]["legal_balls"], "conceded": row["bowling"]["conceded"],
                                                          "wickets": row["bowling"]["wickets"],
                                                          "economy": rate(row["bowling"]["conceded"], row["bowling"]["legal_balls"], 6)}} for phase, row in player_phase[pid].items()},
                            "venue": {venue: {"batting": {"balls_faced": row["batting"]["legal_balls"], "runs": row["batting"]["runs"]},
                                              "bowling": {"legal_balls": row["bowling"]["legal_balls"], "conceded": row["bowling"]["conceded"], "wickets": row["bowling"]["wickets"]}}
                                      for venue, row in player_venue[pid].items()},
                            "recent_matches": history[-20:], "recent_fantasy_points": [row.get("fantasy_points") for row in history[-5:]],
                            "matchups": {bowler: {"deliveries": row["deliveries"], "runs": row["runs"], "dismissals": row["dismissals"]}
                                         for (b, bowler), row in matchups.items() if b == pid}}
    venues_out = {}
    for venue, stats in venues.items():
        venues_out[venue] = {"matches": stats["matches"], "season_range": [min(stats["seasons"]), max(stats["seasons"])],
                            "first_innings": distribution(stats["first"]), "second_innings": distribution(stats["second"]),
                            "decided_matches": stats["decided"], "ties": stats["ties"], "no_result": stats["no_result"],
                            "bat_first_win_percentage": rate(stats["bat_first_wins"], stats["decided"], 100),
                            "chasing_win_percentage": rate(stats["chasing_wins"], stats["decided"], 100),
                            "batting_strike_rate": rate(sum(row["runs"] for row in stats["phases"].values()), sum(row["legal_balls"] for row in stats["phases"].values()), 100),
                            "bowling_economy": rate(sum(row["conceded"] for row in stats["phases"].values()), sum(row["legal_balls"] for row in stats["phases"].values()), 6),
                            "phases": {phase: {**row, "strike_rate": rate(row["runs"], row["legal_balls"], 100)} for phase, row in stats["phases"].items()},
                            "seasons": {season: {"matches": row["matches"], "first_innings": distribution(row["first"]), "second_innings": distribution(row["second"])}
                                        for season, row in stats["seasons"].items()},
                            "venue_register": venue_register.get(matches_by_venue(matches, venue)),
                            "pace_wickets": NOT_VERIFIED, "spin_wickets": NOT_VERIFIED,
                            "pitch_condition": NOT_VERIFIED, "boundary_dimensions": NOT_VERIFIED, "weather": NOT_VERIFIED,
                            "source": SOURCE}
    counts = {"matches": len(matches), "all_deliveries": len(raw_records),
              "legal_deliveries": sum(row["totals"]["legal_balls"] for match in matches for row in match["innings"] if not row["super_over"]),
              "players": len(players_out), "venues": len(venues_out), "registry_players": len(people),
              "registry_venues": len(venue_register), "wwbb_matches": 0, "validation_failures": len(failures)}
    result = {"schema_version": "disha.bbl.evidence.v1", "status": "OBSERVED_RESEARCH_EVIDENCE_NOT_MODEL_CERTIFICATION",
              "competition": COMPETITION, "gender": "male", "format": "T20",
              "source": {"archive": SOURCE, "archive_sha256": sha(Path(zip_path).read_bytes()),
                         "retrieved_at": retrieved_at or datetime.now(timezone.utc).isoformat(), "licence": LICENSE,
                         "people_register": "https://cricsheet.org/register/people.csv", "venue_register": "https://cricsheet.org/register/venues.csv"},
              "counts": counts, "seasons": dict(sorted(Counter(match["season"] for match in matches).items())),
              "missing_fields": missing_fields(matches), "unsupported_replay_events": dict(unsupported),
              "physical_pitch_measurements": NOT_VERIFIED,
              "fantasy_scoring": {"rule_version": RULE_VERSION, "roles": "NOT VERIFIED; reconstruction uses declared roles, not official platform roles",
                                  "run_out_directness": "NOT VERIFIED; existing replay uses indirect attribution"},
              "match_index": matches, "players": players_out, "venues": venues_out, "deliveries": raw_records,
              "validation_failures": failures}
    warehouse = CricketEvidenceWarehouse()
    warehouse.ingest("cricsheet/bbl_male/" + result["source"]["archive_sha256"][:12],
                     [(match["match_id"], json.loads(zipfile.ZipFile(zip_path).read(match["match_id"] + ".json"))) for match in matches])
    result["canonical_warehouse"] = {"source": "cricsheet/bbl_male/" + result["source"]["archive_sha256"][:12],
                                     "matches": len(warehouse.matches)}
    return result, warehouse


def matches_by_venue(matches, venue):
    return next((match["venue_id"] for match in matches if match["venue"] == venue), None)


def missing_fields(matches):
    fields = ("city", "powerplays", "players", "registry", "toss", "outcome", "season", "venue")
    counts = Counter()
    for match in matches:
        for field in fields:
            if field == "target":
                continue
            if field == "players":
                counts[field] += not match["squads"]
            elif field == "registry":
                counts[field] += not all(match["squads"])
            else:
                counts[field] += match.get(field) is None
        if any(row["target"] is not None for row in match["innings"]):
            counts["target_supplied"] += 1
        elif match["outcome"].get("winner") or match["outcome"].get("result"):
            counts["target_not_applicable_or_not_supplied"] += 1
    return dict(counts)


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False, default=dict) + "\n")
    return path
