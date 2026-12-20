"""Independent historical scorecard reconstruction (not a model/contest validation).

Run from DISHA-1.1 with a sourced, immutable men's BBL JSON zip. Does not
read prediction artifacts, change training, register fixtures, or promote.
The top K are exact for the stated RELAXED proxy: 22 source-listed players,
11 per entry, ordered distinct captain and vice, no unverifiable platform
roles, credit constraints or actual contest field.
"""
import argparse
import csv
from collections import Counter, defaultdict
import hashlib
import heapq
import json
from pathlib import Path
import zipfile

from gl_engine.historical_replay import replay_match
from gl_engine.complete_events import empty_player
from gl_engine.official_scoring import RULE_VERSION, score_official

SCOPE = "RECONSTRUCTED_CURRENT_RULES_RELAXED_NOT_ACTUAL_CONTEST"
SOURCE = "https://cricsheet.org/downloads/bbl_male_json.zip"


def rank_teams(points, k=100, size=11):
    """Exact descending prefix. Choose C/VC first, then best subsets of others.

    Each pair's sorted subset states start at the maximum. Incrementing
    any index (while preserving strict order) never increases points.
    Every valid subset is reachable by these increments. A global heap
    merges the ordered pair frontiers; visited states eliminate duplicate paths.
    Computation is exact in doubled-point integer units.
    """
    ids = sorted(points)
    if size < 2 or len(ids) < size or k < 1:
        raise ValueError("Invalid ranking size")
    if any(v != int(v) for v in points.values()):
        raise ValueError("Expected integral base points")
    p = {i: int(v) for i, v in points.items()}
    pairs, heap = {}, []
    initial = tuple(range(size - 2))
    for c in ids:
        for v in ids:
            if c == v:
                continue
            others = tuple(sorted((i for i in ids if i not in (c,v)),
                                  key=lambda i: (-p[i], i)))
            pairs[c,v] = others, {initial}
            total = 4*p[c] + 3*p[v] + 2*sum(p[others[j]] for j in initial)
            heap.append((-total,c,v,initial))
    heapq.heapify(heap)
    previous = None
    rank = 0
    for position in range(1, k+1):
        if not heap:
            break
        negative,c,v,state = heapq.heappop(heap)
        score = -negative
        if score != previous:
            rank = position
            previous = score
        others, visited = pairs[c,v]
        yield {"position":position,"rank":rank,"points":score/2,
               "captain_id":c,"vice_id":v,
               "player_ids":sorted([c,v]+[others[j] for j in state])}
        for j, x in enumerate(state):
            if x+1 >= len(others) or (j+1<len(state) and x+1>=state[j+1]):
                continue
            child = state[:j]+(x+1,)+state[j+1:]
            if child in visited:
                continue
            visited.add(child)
            child_negative = negative + 2*(p[others[x]]-p[others[x+1]])
            heapq.heappush(heap,(child_negative,c,v,child))


def score(stats, role, playing):
    return score_official(match_format="T20", runs=stats["runs"],
        fours=stats["fours"], sixes=stats["sixes"],
        balls_faced=stats["balls"], wickets=stats["wickets"],
        overs_bowled=stats["legal_balls"]//6+(stats["legal_balls"]%6)/10,
        runs_conceded=stats["conceded"], dots=stats["dots"],
        maidens=stats["maidens"], bowled_lbw=stats["bowled_lbw"],
        catches=stats["catches"], stumpings=stats["stumpings"],
        run_outs_direct=stats["run_outs_direct"],
        run_outs_indirect=stats["run_outs_indirect"],
        was_dismissed=stats["out"], is_playing=playing,
        role=role)["base_points"]


def run(source, out, top_k=100):
    out.mkdir(parents=True, exist_ok=False)
    counts=Counter()
    roster_sizes=Counter()
    seasons=Counter()
    season_totals=defaultdict(lambda: [0,0,0])
    alltime=defaultdict(lambda: [0,0,0])
    names_seen={}
    all_matches=[]
    seen=set()
    player_count=0
    team_count=0
    player_fields=list(empty_player())
    with (out/"player_match_scores.csv").open("w",newline="",encoding="utf-8") as pf,          (out/"reconstructed_xi_leaderboard.csv").open("w",newline="",encoding="utf-8") as tf:
        pw=csv.DictWriter(pf,fieldnames=["match_id","date","season","team","player_id","player_name","source_listed",
            "score_status","proxy_playing_points","non_bowler_proxy_points","bowler_proxy_points","player_rank"]+player_fields)
        tw=csv.DictWriter(tf,fieldnames=["match_id","date","season","position","rank","points","captain_id","captain_name","vice_id","vice_name","player_ids","player_names","scope"])
        pw.writeheader();tw.writeheader()
        with zipfile.ZipFile(source) as archive:
            for member in sorted(archive.namelist()):
                path=Path(member)
                if path.suffix!=".json":
                    continue
                raw=archive.read(member)
                doc=json.loads(raw); info=doc["info"]
                mid=path.stem
                if mid in seen:
                    raise ValueError("Duplicate match ID")
                seen.add(mid)
                if info.get("gender")!="male" or info.get("event",{}).get("name")!="Big Bash League" or info.get("match_type")!="T20":
                    raise ValueError("Archive must contain only men's BBL")
                date=max(info["dates"]); season=str(info["season"])
                seasons[season]+=1
                registry=info["registry"]["people"]
                identity={i:n for n,i in registry.items()}
                teams={registry[n]:t for t,roster in info["players"].items() for n in roster}
                total_listed=sum(map(len,info["players"].values()))
                strict_xi=len(info["players"])==2 and all(len(v)==11 for v in info["players"].values()) and len(teams)==22
                roster_sizes[str(total_listed)]+=1
                outcome=info.get("outcome",{})
                innings=[]
                for inn in doc.get("innings",[]):
                    deliveries=[b for over in inn.get("overs",[]) for b in over["deliveries"]]
                    innings.append({"team":inn["team"],"super_over":bool(inn.get("super_over")),
                        "runs":sum(b["runs"]["total"] for b in deliveries),
                        "wickets":sum(w["kind"] not in ("retired hurt","retired not out") for b in deliveries for w in b.get("wickets",[])),
                        "legal_balls":sum(not (b.get("extras",{}).get("wides") or b.get("extras",{}).get("noballs")) for b in deliveries)})
                match={"match_id":mid,"date":date,"season":season,"venue":info.get("venue"),"teams":info["teams"],
                    "scorecard_sha256":hashlib.sha256(raw).hexdigest(),"source_created":doc.get("meta",{}).get("created"),"source_listed_count":total_listed,
                    "outcome":outcome,"innings":innings,"toss":info.get("toss"),"source":SOURCE}
                stats={}
                try:
                    replay=replay_match(doc)
                    stats=replay["players"]
                    if replay["unsupported_events"]:
                        status="UNSUPPORTED_EVENTS"
                        match["detail"]=replay["unsupported_events"]
                    elif outcome.get("result")=="no result":
                        status="NO_RESULT"
                    elif not strict_xi:
                        status="AMBIGUOUS_SOURCE_ROSTER"
                    else:
                        status="SCORED_RELAXED_SOURCE_XI"
                except (ValueError,KeyError,TypeError) as exc:
                    status="REPLAY_ERROR"
                    match["detail"]=str(exc)
                # Missing source roster roles, substitute directness, credits and
                # platform field are NEVER inferred. Stats retained, points only
                # when a conventional 22-person source roster and replay exist.
                scored={}
                variants={}
                if status=="SCORED_RELAXED_SOURCE_XI":
                    try:
                        for pid in teams:
                            card=stats.get(pid,empty_player())
                            scored[pid]=score(card,"BAT",True)
                            variants[pid]=score(card,"BOWL",True)
                    except (TypeError,ValueError) as exc:
                        status="SCORING_ERROR";match["detail"]=str(exc);scored.clear();variants.clear()
                player_rank={}
                last=None
                for n,pid in enumerate(sorted(scored,key=lambda p:(-scored[p],p)),1):
                    if scored[pid]!=last: rank=n;last=scored[pid]
                    player_rank[pid]=rank
                for pid in sorted(set(teams)|set(stats)):
                    names_seen[pid]=identity.get(pid,pid)
                    row={"match_id":mid,"date":date,"season":season,"team":teams.get(pid,""),
                        "player_id":pid,"player_name":identity.get(pid,pid),"source_listed":pid in teams,
                        "score_status":status,"proxy_playing_points":4 if pid in scored else "",
                        "non_bowler_proxy_points":scored.get(pid,""),"bowler_proxy_points":variants.get(pid,""),
                        "player_rank":player_rank.get(pid,"")}
                    row.update(stats.get(pid,empty_player()) if stats or status=="SCORED_RELAXED_SOURCE_XI" else {})
                    pw.writerow(row);player_count+=1
                    if pid in scored:
                        for agg in (season_totals[season,pid],alltime[pid]):
                            agg[0]+=1;agg[1]+=scored[pid];agg[2]=max(agg[2],scored[pid])
                for entry in rank_teams(scored,top_k) if scored else ():
                    ids=entry.pop("player_ids")
                    if entry["position"]==1:
                        match["relaxed_best_points"]=entry["points"]
                        match["relaxed_best_captain_id"]=entry["captain_id"]
                        match["relaxed_best_vice_id"]=entry["vice_id"]
                    tw.writerow({"match_id":mid,"date":date,"season":season,**entry,
                        "captain_name":identity[entry["captain_id"]],"vice_name":identity[entry["vice_id"]],
                        "player_ids":"|".join(ids),"player_names":"|".join(identity[i] for i in ids),"scope":SCOPE})
                    team_count+=1
                counts[status]+=1
                match["status"]=status
                all_matches.append(match)
    (out/"match_index.json").write_text(json.dumps(sorted(all_matches,key=lambda x:(x["date"],x["match_id"])),indent=2,ensure_ascii=False))
    for filename, groups in [("season_player_leaderboard.csv",season_totals),("all_time_player_leaderboard.csv",alltime)]:
        with (out/filename).open("w",newline="",encoding="utf-8") as f:
            w=csv.writer(f)
            w.writerow(["season","rank","player_id","player_name","matches_scored","total_non_bowler_proxy_points","mean_non_bowler_proxy_points","best_match_points"])
            by=defaultdict(list)
            for key,row in groups.items():
                season,pid=key if isinstance(key,tuple) else ("ALL",key)
                by[season].append((pid,row))
            for season,rows in sorted(by.items()):
                rank=0;last=None
                for pos,(pid,(n,total,best)) in enumerate(sorted(rows,key=lambda item:(-item[1][1],item[0])),1):
                    if total!=last: rank=pos;last=total
                    w.writerow([season,rank,pid,names_seen[pid],n,total,round(total/n,3),best])
    summary={"schema_version":"disha.bbl.historical-leaderboard.v1","scope":SCOPE,
        "source":SOURCE,"archive_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
        "score_profile":RULE_VERSION,"matches":len(all_matches),"date_range":[min(m["date"] for m in all_matches),max(m["date"] for m in all_matches)],
        "seasons":dict(sorted(seasons.items())),"roster_sizes":dict(roster_sizes),"match_status_counts":dict(counts),
        "player_match_rows":player_count,"xi_leaderboard_rows":team_count,"top_k_per_scored_match":top_k,
        "official_contest_entries":0,"historical_credits_verified":False,"historical_player_roles_verified":False,
        "historic_scoring_rules_verified":False,"actual_contest_ranks_verified":False,
        "participation_assumption":"22 source-listed players treated as playing (4 points). Excludes non-22, no-result, unsupported replay.",
        "role_assumption":"Each source-listed player scored as a non-bowler for ranking; alternative bowler point total exposed in player-match table.",
        "runout_assumption":"Historical replay assumes indirect run-out attribution. Super overs excluded from fantasy scoring.",
        "qualification_count_increment":0,"independence_attestation":False}
    (out/"manifest.json").write_text(json.dumps(summary,indent=2))
    return summary


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--top-k",type=int,default=100)
    a=p.parse_args()
    print(json.dumps(run(a.archive,a.output,a.top_k),indent=2))
