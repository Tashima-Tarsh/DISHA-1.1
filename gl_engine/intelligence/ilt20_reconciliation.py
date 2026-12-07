"""Reconcile a user-supplied ILT20 fixture snapshot against observed innings.

No fuzzy player identities, no fabricated future playoff participants, no
promotion of summary-only records to delivery coverage. Read-only on inputs.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import re

def legal_balls(overs):
    s=str(overs)
    if not re.fullmatch(r"\d+(?:\.[0-5])?", s):
        raise ValueError("Invalid cricket overs notation")
    a, _, b=s.partition(".")
    return 6*int(a)+int(b or 0)

def reconcile(seed, innings, superovers=()):
    teams={t["code"]:t["name"] for t in seed["teams"]}
    assert len(teams)==6 and len(seed["fixtures"])==34
    assert sum(len(t["announced_players"]) for t in seed["teams"])==145
    assert Counter(f["status"] for f in seed["fixtures"])=={"completed":19,"scheduled_at_cutoff":15}
    assert Counter(f["stage"] for f in seed["fixtures"])["league"]==30
    assert Counter(t for f in seed["fixtures"] if f["stage"]=="league" for t in f["teams"])==dict.fromkeys(teams,10)
    by_id=defaultdict(list)
    for r in innings: by_id[r["match_id"]].append(r)
    super_by_id=defaultdict(list)
    for r in superovers: super_by_id[r["match_id"]].append(r)
    out=[]; used=set()
    for f in seed["fixtures"]:
        expected_teams={teams.get(t,t) for t in f["teams"]}
        candidates=[(mid,rs) for mid,rs in by_id.items()
                    if rs[0]["match_date"]==f["date"] and
                    {r["batting_team"] for r in rs}==expected_teams]
        start=datetime.fromisoformat(f["date"]+"T"+f["scheduled_time_ist"]+":00+05:30").astimezone(timezone.utc).isoformat()
        item={"match_number":f["match_number"],"date":f["date"],"start_utc":start,"seed_status":f["status"],"source_match_id":None,"coverage":"NOT_AVAILABLE_AT_SNAPSHOT","conflicts":[]}
        if f["status"]=="completed":
            item["coverage"]="SUMMARY_ONLY"
            if len(candidates)>1: item["conflicts"].append("AMBIGUOUS_MATCH_ID")
            elif len(candidates)==1:
                mid,rs=candidates[0]
                if mid in used: raise ValueError("Duplicate archive match mapping")
                used.add(mid); item["source_match_id"]=mid
                item["coverage"]="OBSERVED_DELIVERIES_RECONCILED"
                actual={r["batting_team"]:(int(r["runs"]),int(r["wickets"]),int(r["legal_balls"])) for r in rs}
                expected={}
                for i in f["innings"]:
                    runs,wickets=map(int,i["score"].split("/"))
                    expected[teams[i["team"]]]=(runs,wickets,legal_balls(i["overs"]))
                if expected!=actual:item["conflicts"].append("INNINGS_TOTALS_OR_BALLS_MISMATCH")
                winner=rs[0]["winner"]
                if winner!=teams[f["winner"]]:
                    so=super_by_id[mid]
                    if f.get("margin")=="super-over" and len(so)==2 and int(so[0]["runs"])!=int(so[1]["runs"]):
                        so_winner=max(so,key=lambda r:int(r["runs"]))["batting_team"]
                        if so_winner==teams[f["winner"]]:item["winner_evidence"]="SUPER_OVER_DELIVERY_TOTALS"
                        else:item["conflicts"].append("SUPER_OVER_WINNER_CONFLICT")
                    else:item["conflicts"].append("WINNER_NOT_RECONCILED")
                else:item["winner_evidence"]="WAREHOUSE_OUTCOME"
                if item["conflicts"]:item["coverage"]="OBSERVED_DELIVERIES_CONFLICT"
        elif candidates:item["conflicts"].append("WAREHOUSE_RECORD_AFTER_SEED_STATUS")
        out.append(item)
    return {"cutoff":seed["cutoff"],"coverage_counts":dict(Counter(r["coverage"] for r in out)),
            "matches":out,"unmapped_warehouse_matches":sorted(set(by_id)-used),
            "full_scorecard_certified":False,"live_verified":False}
