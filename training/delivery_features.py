import os
import sys
import copy
import json
import zipfile
import datetime
from pathlib import Path
import boto3

try:
    import pandas as pd
    import pyarrow.parquet as pq
except ImportError:  # Inference packages use the statistical helpers without dataset IO.
    pd = None
    pq = None

DATA_DIR = Path("/opt/disha-training/disha-data")
RAW_DIR = DATA_DIR / "raw"
FEATURE_DIR = DATA_DIR / "features"
MANIFEST_DIR = DATA_DIR / "manifests"
BUCKET = "disha11-cricket-data-prod"

OUTCOMES = ["0","1","2","3","4","6","WICKET","WIDE","NO_BALL"]
CREDITED = {"bowled","caught","caught and bowled","lbw","stumped","hit wicket"}
from gl_engine.intelligence.delivery import FORMAT_PHASES
ROLE_MAP = {"WK":"WK","WICKETKEEPER":"WK","WICKET KEEPER":"WK","BAT":"BAT","BATTER":"BAT","BATSMAN":"BAT","AR":"AR","ALL-ROUNDER":"AR","ALLROUNDER":"AR","BOWL":"BOWL","BOWLER":"BOWL"}

def empty_player_stat():
    return {
        "batting": {
            "matches":0,"deliveries":0,"runs":0,"dismissals":0,"fours":0,"sixes":0,"dots":0,"boundaries":0,
            "phase_deliveries":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0},"phase_runs":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0},
            "recent":[]
        },
        "bowling": {
            "matches":0,"deliveries":0,"wickets":0,"runs_conceded":0,"dots":0,
            "phase_deliveries":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0},"phase_runs_conceded":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0},"phase_wickets":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0},
            "recent":[]
        },
        "fielding": {"catches":0,"matches":0}
    }

def empty_matchup():
    return {"deliveries":0,"batter_runs":0,"dismissals":0,"dots":0,"boundaries":0}

def fmt_phase(over_no, format_name):
    pp_end, death_start = FORMAT_PHASES[format_name]
    if over_no < pp_end:
        return "POWERPLAY"
    if over_no < death_start:
        return "MIDDLE"
    return "DEATH"

def classify(row):
    runs = row.get("runs", {})
    r = runs.get("batter", 0)
    e = runs.get("extras", 0)
    total = runs.get("total", 0)
    wickets = row.get("wickets", [])
    extras = row.get("extras", {})
    if any(type(x) is not int or x < 0 for x in (r, e, total)) or r + e != total:
        return None
    if wickets:
        if (len(wickets) == 1 and total == 0 and not extras and wickets[0].get("kind") in CREDITED and wickets[0].get("player_out") == row.get("batter")):
            return "WICKET"
        return None
    if r == 0 and e == 1:
        if extras == {"wides": 1}:
            return "WIDE"
        if extras == {"noballs": 1}:
            return "NO_BALL"
    if not extras and e == 0 and str(r) in OUTCOMES[:6] and not runs.get("non_boundary", False):
        return str(r)
    return None

def normalize_role(value):
    if value is None:
        return "UNKNOWN"
    if isinstance(value, str):
        token = value.upper().strip()
    elif isinstance(value, dict):
        roles = value.get("roles", [])
        if isinstance(roles, list) and roles:
            token = str(roles[0]).upper().strip()
        else:
            token = str(value).upper().strip()
    elif isinstance(value, list):
        token = str(value[0]).upper().strip() if value else "UNKNOWN"
    else:
        token = str(value).upper().strip()
    return ROLE_MAP.get(token, "UNKNOWN")

def batting_features(st, phase):
    d = st["batting"]
    deliveries = d["deliveries"]
    runs = d["runs"]
    dismissals = d["dismissals"]
    pd_ = d["phase_deliveries"]
    pr = d["phase_runs"]
    return {
        "matches_played": d["matches"],
        "deliveries_faced": deliveries,
        "runs": runs,
        "dismissals": dismissals,
        "strike_rate": (runs / deliveries * 100.0) if deliveries else 0.0,
        "average": (runs / dismissals if dismissals else runs),
        "dot_pct": (d["dots"] / deliveries if deliveries else 0.0),
        "boundary_pct": (d["boundaries"] / deliveries if deliveries else 0.0),
        "fours": d["fours"],
        "sixes": d["sixes"],
        "powerplay_sr": (pr["POWERPLAY"] / pd_["POWERPLAY"] * 100.0) if pd_["POWERPLAY"] else 0.0,
        "middle_sr": (pr["MIDDLE"] / pd_["MIDDLE"] * 100.0) if pd_["MIDDLE"] else 0.0,
        "death_sr": (pr["DEATH"] / pd_["DEATH"] * 100.0) if pd_["DEATH"] else 0.0,
        "current_phase_sr": (pr.get(phase, 0) / pd_.get(phase, 1) * 100.0) if phase and pd_.get(phase, 0) else 0.0,
    }

def bowling_features(st, phase):
    d = st["bowling"]
    deliveries = d["deliveries"]
    wickets = d["wickets"]
    runs = d["runs_conceded"]
    pd_ = d["phase_deliveries"]
    pr = d["phase_runs_conceded"]
    overs = deliveries / 6.0
    return {
        "matches_bowled": d["matches"],
        "deliveries_bowled": deliveries,
        "overs_bowled": overs,
        "wickets": wickets,
        "runs_conceded": runs,
        "economy": (runs / overs if overs else 0.0),
        "average": (runs / wickets if wickets else runs),
        "dot_pct": (d["dots"] / deliveries if deliveries else 0.0),
        "powerplay_economy": (pr["POWERPLAY"] / (pd_["POWERPLAY"] / 6.0) if pd_["POWERPLAY"] else 0.0),
        "middle_economy": (pr["MIDDLE"] / (pd_["MIDDLE"] / 6.0) if pd_["MIDDLE"] else 0.0),
        "death_economy": (pr["DEATH"] / (pd_["DEATH"] / 6.0) if pd_["DEATH"] else 0.0),
        "current_phase_economy": (pr.get(phase, 0) / (pd_.get(phase, 1) / 6.0) if phase and pd_.get(phase, 0) else 0.0),
    }

def matchup_features(st):
    d = st
    deliveries = d["deliveries"]
    return {
        "matchup_deliveries": deliveries,
        "matchup_strike_rate": (d["batter_runs"] / deliveries * 100.0) if deliveries else 0.0,
        "matchup_dismissal_pct": (d["dismissals"] / deliveries if deliveries else 0.0),
        "matchup_dot_pct": (d["dots"] / deliveries if deliveries else 0.0),
        "matchup_boundary_pct": (d["boundaries"] / deliveries if deliveries else 0.0),
        "matchup_economy": (d["batter_runs"] / (deliveries / 6.0) if deliveries else 0.0),
    }

def recent_features(hist, kind):
    last5 = hist[-5:]
    if not last5:
        return {"recent_matches":0,"recent_strike_rate":0.0,"recent_runs":0.0,"recent_wickets":0,"recent_economy":0.0,"sample_reliability":0.0}
    if kind == "batting":
        sr = sum(x["strike_rate"] for x in last5) / len(last5)
        runs = sum(x["runs"] for x in last5)
        return {"recent_matches":len(last5),"recent_strike_rate":sr,"recent_runs":float(runs),"recent_wickets":0.0,"recent_economy":0.0,"sample_reliability":min(len(last5),5)/5.0}
    econ = sum(x["economy"] for x in last5) / len(last5)
    wickets = sum(x["wickets"] for x in last5)
    return {"recent_matches":len(last5),"recent_strike_rate":0.0,"recent_runs":0.0,"recent_wickets":float(wickets),"recent_economy":econ,"sample_reliability":min(len(last5),5)/5.0}

def new_match_batting():
    return {"deliveries":0,"runs":0,"dismissals":0,"fours":0,"sixes":0,"dots":0,"boundaries":0,"phase_deliveries":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0},"phase_runs":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0}}

def new_match_bowling():
    return {"deliveries":0,"wickets":0,"runs_conceded":0,"dots":0,"phase_deliveries":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0},"phase_runs_conceded":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0},"phase_wickets":{"POWERPLAY":0,"MIDDLE":0,"DEATH":0}}

def update_batting(st, row, phase):
    d = st["batting"]
    runs = row.get("runs", {})
    batter_runs = runs.get("batter", 0)
    total = runs.get("total", 0)
    extras = row.get("extras", {})
    extras_total = runs.get("extras", 0)
    d["deliveries"] += 1
    d["runs"] += batter_runs
    d["phase_deliveries"][phase] += 1
    d["phase_runs"][phase] += batter_runs
    if batter_runs == 4:
        d["fours"] += 1
        d["boundaries"] += 1
    if batter_runs == 6:
        d["sixes"] += 1
        d["boundaries"] += 1
    if batter_runs == 0 and extras_total == 0:
        d["dots"] += 1
    wickets = row.get("wickets", [])
    if wickets and wickets[0].get("player_out") == row.get("batter") and wickets[0].get("kind") in CREDITED:
        d["dismissals"] += 1

def update_bowling(st, row, phase):
    d = st["bowling"]
    runs = row.get("runs", {})
    total = runs.get("total", 0)
    extras_total = runs.get("extras", 0)
    d["deliveries"] += 1
    d["runs_conceded"] += total
    d["phase_deliveries"][phase] += 1
    d["phase_runs_conceded"][phase] += total
    if total == 0 and extras_total == 0:
        d["dots"] += 1
    wickets = row.get("wickets", [])
    if wickets and wickets[0].get("player_out") == row.get("batter") and wickets[0].get("kind") in CREDITED:
        d["wickets"] += 1
        d["phase_wickets"][phase] += 1

def update_matchup(st, row):
    runs = row.get("runs", {})
    batter_runs = runs.get("batter", 0)
    extras_total = runs.get("extras", 0)
    st["deliveries"] += 1
    st["batter_runs"] += batter_runs
    if batter_runs == 4 or batter_runs == 6:
        st["boundaries"] += 1
    if batter_runs == 0 and extras_total == 0:
        st["dots"] += 1
    wickets = row.get("wickets", [])
    if wickets and wickets[0].get("player_out") == row.get("batter") and wickets[0].get("kind") in CREDITED:
        st["dismissals"] += 1

def process_format(format_name, competition, input_dirs, output_prefix, storage=None):
    if pd is None or pq is None:
        raise RuntimeError("Dataset generation requires pandas and pyarrow")
    FEATURE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    storage = storage or boto3.client("s3")
    matches = []
    for input_dir in input_dirs:
        for path in sorted(input_dir.rglob("*.json")):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    doc = json.load(f)
            except Exception:
                continue
            info = doc.get("info", {})
            ids = info.get("match_ids", [])
            match_id = ids[0] if ids else path.stem
            dates = info.get("dates", [])
            date = min(dates) if dates else None
            matches.append({"date": date, "match_id": match_id, "path": path, "doc": doc})
    matches.sort(key=lambda x: (x["date"] if x["date"] else "", x["match_id"]))
    player_stats = {}
    matchup_stats = {}
    venue_stats = {}
    rows = []
    total_matches = 0
    total_deliveries = 0
    total_training_rows = 0
    dates_seen = []
    seen_matches = set()
    for rec in matches:
        if rec["match_id"] in seen_matches:
            raise ValueError(f"Duplicate match ID: {rec['match_id']}")
        seen_matches.add(rec["match_id"])
    for date in sorted({rec["date"] for rec in matches}):
        day_matches = [rec for rec in matches if rec["date"] == date]
        day_venue_updates = []
        day_player_updates = []
        day_matchup_updates = []
        # Date-only evidence cannot order same-day matches. Freeze all player,
        # matchup and venue inputs before emitting this date's delivery rows.
        historical_players = {pid: copy.deepcopy(st) for pid, st in player_stats.items()}
        historical_matchups = {key: copy.deepcopy(st) for key, st in matchup_stats.items()}
        # Build every delivery row from the same pre-date historical state.
        # Intra-match delivery outcomes are targets, not features for that match.
        historical_players = {pid: copy.deepcopy(st) for pid, st in player_stats.items()}
        historical_matchups = {key: copy.deepcopy(st) for key, st in matchup_stats.items()}
        for rec in day_matches:
            doc = rec["doc"]
            info = doc.get("info", {})
            match_id = rec["match_id"]
            if date:
                dates_seen.append(date)
            teams = info.get("teams", [])
            if len(teams) < 2:
                continue
            team_a, team_b = teams[:2]
            registry = info.get("registry", {}).get("people", {})
            venue = info.get("venue")
            toss = info.get("toss", {})
            toss_winner, toss_decision = toss.get("winner"), toss.get("decision")
            innings_list = doc.get("innings", [])
            all_players = []
            for team in teams:
                all_players.extend(info.get("players", {}).get(team, []))
            team_roster = {}
            for team in teams:
                counts = {"WK":0,"BAT":0,"AR":0,"BOWL":0,"UNKNOWN":0,"role_data_available":0}
                for pid in info.get("players", {}).get(team, []):
                    counts[normalize_role(registry.get(pid))] += 1
                team_roster[team] = counts
            current_match = {pid: {"batting": new_match_batting(), "bowling": new_match_bowling()} for pid in all_players}
            current_matchup = {}
            for innings_index, innings in enumerate(innings_list):
                innings_no = innings_index + 1
                batting_team = innings.get("team")
                bowling_team = team_b if batting_team == team_a else team_a
                toss_advantage = ((toss_winner == batting_team and toss_decision == "bat") if innings_no == 1
                                  else (toss_winner != batting_team and toss_decision == "field"))
                vs_key = (venue, innings_no, batting_team)
                vs = venue_stats.get(vs_key, {"deliveries":0,"runs":0,"wickets":0})
                update = {"deliveries":0,"runs":0,"wickets":0}
                day_venue_updates.append((vs_key, update))
                for over in innings.get("overs", []):
                    over_no = over.get("over", 0)
                    phase = fmt_phase(over_no, format_name)
                    for ball_index, row in enumerate(over.get("deliveries", [])):
                        batter, bowler = row.get("batter"), row.get("bowler")
                        bat_st = historical_players.get(batter, empty_player_stat())
                        bowl_st = historical_players.get(bowler, empty_player_stat())
                        mu_key = (batter, bowler)
                        mu_st = historical_matchups.get(mu_key, empty_matchup())
                        matchup = current_matchup.setdefault(mu_key, empty_matchup())
                        outcome = classify(row)
                        if outcome is None:
                            update_batting(current_match[batter], row, phase)
                            update_bowling(current_match[bowler], row, phase)
                            update_matchup(matchup, row)
                            continue
                        total_deliveries += 1
                        total_training_rows += 1
                        row_features = {"match_id":match_id,"date":date,"format":format_name,"competition":competition,
                            "innings":innings_no,"over":over_no,"ball":ball_index+1,"phase":phase,
                            "batting_team":batting_team,"bowling_team":bowling_team,"toss_winner":toss_winner,
                            "toss_decision":toss_decision,"toss_advantage":bool(toss_advantage),"batter":batter,"bowler":bowler,"target":outcome}
                        for k, v in batting_features(bat_st, phase).items():
                            row_features["bat_" + k] = v
                        for k, v in bowling_features(bowl_st, phase).items():
                            row_features["bowl_" + k] = v
                        for k, v in matchup_features(mu_st).items():
                            row_features["matchup_" + k] = v
                        row_features["venue_avg_runs_per_delivery"] = vs["runs"] / vs["deliveries"] if vs["deliveries"] else 0.0
                        row_features["venue_wicket_rate"] = vs["wickets"] / vs["deliveries"] if vs["deliveries"] else 0.0
                        for role in ("wk","bat","ar","bowl","unknown"):
                            row_features["team_" + role + "_count"] = team_roster[batting_team][role.upper()]
                        row_features["team_role_data_available"] = float(team_roster[batting_team]["role_data_available"])
                        opp_sr_sum, opp_econ_sum, opp_count = 0.0, 0.0, 0
                        for pid in info.get("players", {}).get(bowling_team, []):
                            st = historical_players.get(pid, empty_player_stat())
                            opp_sr_sum += st["batting"]["recent"][-1]["strike_rate"] if st["batting"]["recent"] else 0.0
                            opp_econ_sum += st["bowling"]["recent"][-1]["economy"] if st["bowling"]["recent"] else 0.0
                            opp_count += 1
                        row_features["opp_recent_batting_sr"] = opp_sr_sum / opp_count if opp_count else 0.0
                        row_features["opp_recent_bowling_economy"] = opp_econ_sum / opp_count if opp_count else 0.0
                        rows.append(row_features)
                        update["deliveries"] += 1
                        update["runs"] += row.get("runs", {}).get("total", 0)
                        if row.get("wickets") and row["wickets"][0].get("kind") in CREDITED:
                            update["wickets"] += 1
                        update_batting(current_match[batter], row, phase)
                        update_bowling(current_match[bowler], row, phase)
                        update_matchup(matchup, row)
            total_matches += 1
            day_player_updates.append((all_players, current_match, current_matchup))
        # Commit player and matchup history only after the whole date is read.
        for all_players, current_match, current_matchup in day_player_updates:
            for pid in all_players:
                cms = current_match[pid]
                st = player_stats.get(pid, empty_player_stat())
                st["batting"]["matches"] += 1
                st["bowling"]["matches"] += 1
                for field in ("deliveries", "runs", "dismissals", "fours", "sixes", "dots", "boundaries", "phase_deliveries", "phase_runs"):
                    value = cms["batting"][field]
                    if isinstance(value, dict):
                        for phase, amount in value.items():
                            st["batting"][field][phase] += amount
                    else:
                        st["batting"][field] += value
                for field in ("deliveries", "wickets", "runs_conceded", "dots", "phase_deliveries", "phase_runs_conceded", "phase_wickets"):
                    value = cms["bowling"][field]
                    if isinstance(value, dict):
                        for phase, amount in value.items():
                            st["bowling"][field][phase] += amount
                    else:
                        st["bowling"][field] += value
                st["batting"]["recent"].append({"deliveries":cms["batting"]["deliveries"],"runs":cms["batting"]["runs"],"dismissals":cms["batting"]["dismissals"],"strike_rate":(cms["batting"]["runs"] / cms["batting"]["deliveries"] * 100.0) if cms["batting"]["deliveries"] else 0.0})
                st["bowling"]["recent"].append({"deliveries":cms["bowling"]["deliveries"],"wickets":cms["bowling"]["wickets"],"runs_conceded":cms["bowling"]["runs_conceded"],"economy":(cms["bowling"]["runs_conceded"] / (cms["bowling"]["deliveries"] / 6.0) if cms["bowling"]["deliveries"] else 0.0)})
                st["batting"]["recent"] = st["batting"]["recent"][-10:]
                st["bowling"]["recent"] = st["bowling"]["recent"][-10:]
                player_stats[pid] = st
            for key, update in current_matchup.items():
                previous = matchup_stats.setdefault(key, empty_matchup())
                for field in update:
                    previous[field] += update[field]
        # Date-only evidence cannot order same-day matches. Commit after every match on that date.
        for key, update in day_venue_updates:
            previous = venue_stats.setdefault(key, {"deliveries":0,"runs":0,"wickets":0})
            for field in update:
                previous[field] += update[field]
    df = pd.DataFrame(rows)
    feature_columns = [c for c in df.columns if c not in ["match_id","date","format","competition","innings","over","ball","phase","batting_team","bowling_team","toss_winner","toss_decision","toss_advantage","batter","bowler","target"]]
    parquet_path = FEATURE_DIR / (format_name.lower() + "_delivery_features.parquet")
    df.to_parquet(parquet_path, index=False)
    storage.upload_file(str(parquet_path), BUCKET, output_prefix + format_name.lower() + "_delivery_features.parquet")
    manifest = {
        "format": format_name,
        "competition": competition,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": "Cricsheet raw JSON extracted on EC2",
        "input_dirs": [str(d) for d in input_dirs],
        "total_matches": total_matches,
        "total_deliveries": total_deliveries,
        "total_training_rows": total_training_rows,
        "date_range": [min(dates_seen) if dates_seen else None, max(dates_seen) if dates_seen else None],
        "feature_columns": feature_columns,
        "output_s3": "s3://" + BUCKET + "/" + output_prefix + format_name.lower() + "_delivery_features.parquet",
        "data_provenance": {"batting":"HISTORICAL_OBSERVED","bowling":"HISTORICAL_OBSERVED","fielding":"HISTORICAL_OBSERVED","matchup":"HISTORICAL_OBSERVED"},
        "leakage_prevention": "Player and matchup features use prior observed deliveries; venue features use only matches completed before the current match. Current-match venue deliveries never affect their own feature row."
    }
    manifest_path = MANIFEST_DIR / ("phase3_" + format_name.lower() + "_feature_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    storage.upload_file(str(manifest_path), BUCKET, "manifests/" + manifest_path.name)
    print(json.dumps({"format":format_name,"matches":total_matches,"deliveries":total_deliveries,"training_rows":total_training_rows,"date_range":[min(dates_seen) if dates_seen else None, max(dates_seen) if dates_seen else None],"output":manifest["output_s3"]}, indent=2))

if __name__ == "__main__":
    odi_dirs = [RAW_DIR / "odis_male"]
    t20_dirs = [RAW_DIR / "it20s_male", RAW_DIR / "t20s_male"]
    process_format("ODI", "international", odi_dirs, "features/")
    process_format("T20", "international", t20_dirs, "features/")
