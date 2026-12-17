"""Bounded full-match pilot on previously exposed, chronological competition folds.

Uses only fold training IDs to estimate delivery probabilities, workloads,
batting positions, credited dismissal types and catch/stumping weights.
Target XI and toss are retrospective source metadata, not independently
timestamped pre-match inputs. Role and run-out limitations are explicit.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import zipfile
import numpy as np
from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.delivery import OUTCOMES, classify, format_phase
from gl_engine.intelligence.event_model import DISMISSALS
from gl_engine.historical_replay import replay_match
from gl_engine.complete_events import empty_player, scorecard_fantasy
from scripts.run_bbl_nested_retrospective import FrequencyModel
from scripts.audit_bbl_joint_backtest import xi_weights, joint_selection


def digest(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for c in iter(lambda:f.read(1024*1024),b""):h.update(c)
    return h.hexdigest()


def doc(z,mid):
    return json.loads(z.read(str(mid)+".json"))


class Priors:
    def __init__(self,z,fold,fmt):
        self.fmt=fmt
        self.positions=defaultdict(lambda:np.ones(11))
        self.balls=Counter();self.appearances=Counter();self.catches=Counter();self.stumps=Counter()
        self.dismissals=defaultdict(Counter)
        def records():
            for mid in fold["training_ids"]:
                d=doc(z,mid);i=d["info"]
                if max(max(i["dates"]),d["meta"]["created"])>=fold["cutoff"]:
                    raise ValueError("Training availability not before cutoff")
                reg=i["registry"]["people"]
                for names in i.get("players",{}).values():
                    self.appearances.update({reg[n] for n in names})
                rows=[]
                for innings in d.get("innings",[]):
                    if innings.get("super_over"):continue
                    hit=False;order=[]
                    for over in innings["overs"]:
                        phase=format_phase(over["over"],fmt)
                        for ball in over["deliveries"]:
                            bat=reg[ball["batter"]];bowl=reg[ball["bowler"]]
                            for pid in (bat,reg[ball["non_striker"]]):
                                if pid not in order:order.append(pid)
                            ex=ball.get("extras",{})
                            self.balls[bowl]+=int(not (ex.get("wides") or ex.get("noballs")))
                            y=classify(ball)
                            if y is not None and not (hit and y=="WICKET"):
                                rows.append((phase,hit,bat,bowl,OUTCOMES.index(y)))
                            # Condition on the classifier's credited-wicket support.
                            if y=="WICKET" and not hit:
                                w=ball["wickets"][0];k=w["kind"]
                                self.dismissals[phase][k]+=1
                                for f in w.get("fielders",[]):
                                    pid=reg.get(f.get("name"))
                                    if pid and k=="caught":self.catches[pid]+=1
                                    if pid and k=="stumped":self.stumps[pid]+=1
                            hit="noballs" in ex or (hit and "wides" in ex)
                    for pos,pid in enumerate(order[:11]):self.positions[pid][pos]+=1
                yield {"rows":rows}
        self.frequency=FrequencyModel(records())
    def conditional_probabilities(self,phase,venue=None):
        c=self.dismissals[phase]
        x={k:float(c[k]+1) if k!="run out" else 0. for k in DISMISSALS}
        s=sum(x.values())
        return {k:v/s for k,v in x.items()}
    def prepare(self,ids):
        xi=[{"id":pid,"role":"BAT"} for pid in sorted(ids)]
        weights={p["id"]:self.balls[p["id"]]/max(1,self.appearances[p["id"]]) for p in xi}
        attack=[p for p in xi if weights[p["id"]]>0]
        if len(attack)<5:raise ValueError("Fewer than five previously observed bowlers")
        keeper=max(ids,key=lambda p:(self.stumps[p],p))
        if self.stumps[keeper]<=0:raise ValueError("No prior stumping-based keeper proxy")
        opportunity={"batting_logits":np.log(np.asarray([self.positions[p["id"]] for p in xi])),
                     "bowling_weights":[weights[p["id"]] for p in attack],"bowler_ids":[p["id"] for p in attack]}
        return xi,attack,keeper,opportunity
    def fielding(self,rng):
        def choose(request):
            if request.dismissal=="stumped":return request.wicketkeeper
            if request.dismissal=="caught":
                ids=request.fielding_xi
                w=np.asarray([self.catches[p]+1 for p in ids],float);w/=w.sum()
                return str(rng.choice(ids,p=w))
            return None
        return choose


def run_match(d,mid,prior,fold,n,seed):
    i=d["info"];reg=i["registry"]["people"]
    if min(i["dates"])<fold["cutoff"] or i.get("outcome",{}).get("method") or i.get("outcome",{}).get("result"):
        raise ValueError("Adjusted, non-win or out-of-fold match")
    if any(inn.get("super_over") for inn in d["innings"]):raise ValueError("Super over excluded")
    teams=i["teams"];t=i["toss"];first=t["winner"] if t["decision"]=="bat" else next(x for x in teams if x!=t["winner"])
    second=next(x for x in teams if x!=first)
    a,b=([reg[p] for p in i["players"][team]] for team in (first,second))
    if len(a)!=11 or len(b)!=11 or len(set(a+b))!=22:raise ValueError("Not two source-listed XIs")
    xa,aa,ka,oa=prior.prepare(a);xb,ab,kb,ob=prior.prepare(b)
    # Predict first using only source XI/toss and frozen prior. No observed fantasy
    # score or target match deliveries are consumed in the simulation.
    predictions={}
    for variant,alpha in (("baseline",None),("candidate",fold.get("selected_alpha"))):
        def model(*,phase,free_hit,batter_id,bowler_id,**kw):
            return prior.frequency.predict(phase,free_hit,batter_id,bowler_id,alpha)
        sim=BallByBallGenerativeSimulator(seed=seed,delivery_model=model,match_format=prior.fmt,
            dismissal_model=prior,fielding_model=prior.fielding(np.random.default_rng(seed+1)),wicketkeeper=ka)
        count=[0]
        def audit(r):
            if not all(t.get("ledger_verified") for t in r["innings"]):raise RuntimeError("Ledger failed")
            count[0]+=1
        result=sim.simulate_match_samples(xa,xb,n_sims=n,bowling_attack_a=aa,bowling_attack_b=ab,
             opportunities={"A":oa,"B":ob},wicketkeeper_b=kb,fielding_xi_a=a,fielding_xi_b=b,ledger_sink=audit)
        x=result["samples"];ids=result["player_ids"]
        if count[0]!=n:raise RuntimeError("Missing audit")
        predictions[variant]={"ids":ids,"samples":x,"team_totals":result["team_totals"],"wickets":result["wickets"],
                              "mcse":float(np.mean(result["mean_points_mcse"])),"audited":count[0],
                              "mean_weights":xi_weights(x.mean(axis=0)),"joint_weights":joint_selection(x)}
    # Observed source replay only after predictions. All-BAT scoring profile and
    # indirect run-out approximation match the previously used development scope.
    if i["match_type"]=="IT20":
        d={**d,"info":{**i,"match_type":"T20"}}
    observed=replay_match(d)
    if observed["unsupported_events"] or len(observed["innings"])!=2:raise ValueError("Unsupported observed replay")
    if [r["team"] for r in observed["innings"]]!=[first,second]:raise ValueError("Innings order mismatch")
    card=observed["players"]
    if set(card)-set(a+b):raise ValueError("Unresolved participant or substitute")
    card={pid:card.get(pid,empty_player()) for pid in a+b}
    points=scorecard_fantasy(card,participation=dict.fromkeys(a+b,True),
                              roles=dict.fromkeys(a+b,"BAT"),match_format=prior.fmt)["player_points"]
    actual_totals=[r["runs"] for r in observed["innings"]];actual_wickets=[r["wickets"] for r in observed["innings"]]
    out={}
    for variant,r in predictions.items():
        x=r["samples"];y=np.asarray([points[p] for p in r["ids"]])
        lo,hi=np.quantile(x,[.1,.9],axis=0)
        out[variant]={"fantasy_mae":float(np.mean(abs(x.mean(axis=0)-y))),
            "coverage":float(np.mean((y>=lo)&(y<=hi))),
            "mean_xi_points":float(y@r["mean_weights"]),"joint_xi_points":float(y@r["joint_weights"]),
            "relaxed_oracle_points":float(y@xi_weights(y)),
            "team_total_mae":float(np.mean(abs(np.asarray([np.mean(r["team_totals"][s]) for s in ("A","B")])-actual_totals))),
            "wicket_mae":float(np.mean(abs(np.asarray([np.mean(r["wickets"][s]) for s in ("A","B")])-actual_wickets))),
            "mean_player_mcse":r["mcse"],"audited_trajectories":r["audited"],
            "player_ids":r["ids"],"joint_samples":x.tolist(),"observed_points":y.tolist()}
    return {"match_id":mid,"date":min(i["dates"]),"observed_totals":actual_totals,"observed_wickets":actual_wickets,
            "metrics":out}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--bbl-archive",required=True);p.add_argument("--bbl-folds",required=True)
    p.add_argument("--competition-root",required=True);p.add_argument("--output",required=True)
    p.add_argument("--simulations",type=int,default=64,choices=(64,128,256));a=p.parse_args()
    root=Path(a.competition_root);out=Path(a.output);out.mkdir(exist_ok=False,parents=True)
    cohorts=("BBL","IPL","ILT20","SA20","PSL","CPL","BPL","LPL","IT20","ODI","HUNDRED")
    summary={}
    for c in cohorts:
        if c=="HUNDRED":
            summary[c]={"status":"NOT_EXECUTED","reason":"Five-ball simulation and reviewed fantasy profile not implemented"}
            continue
        archive=Path(a.bbl_archive) if c=="BBL" else root/"cohorts"/(c+".zip")
        report=Path(a.bbl_folds) if c=="BBL" else root/c/"report.json"
        f=json.loads(report.read_bytes())["folds"][-1];fmt="ODI" if c=="ODI" else "T20"
        rows=[];excluded=[]
        with zipfile.ZipFile(archive) as z:
            if set(f["training_ids"]) & set(f["test_ids"]):raise ValueError("Overlap")
            prior=Priors(z,f,fmt)
            ids=sorted(f["test_ids"],key=lambda mid:(min(doc(z,mid)["info"]["dates"]),mid))
            # Bounded first three valid BBL fixtures and first valid fixture per
            # other competition. Not an exhaustive or independent qualification.
            for mid in ids:
                try:rows.append(run_match(doc(z,mid),mid,prior,f,a.simulations,42))
                except (ValueError,KeyError,RuntimeError) as e:excluded.append({"match_id":mid,"reason":str(e)})
                if len(rows)>=(3 if c=="BBL" else 1):break
        keys=("fantasy_mae","coverage","mean_xi_points","joint_xi_points","relaxed_oracle_points",
              "team_total_mae","wicket_mae","mean_player_mcse")
        metrics={v:{k:float(np.mean([r["metrics"][v][k] for r in rows])) for k in keys} for v in ("baseline","candidate")} if rows else {}
        meta={"status":"PILOT_EXECUTED_NOT_QUALIFIED" if rows else "INSUFFICIENT_EVIDENCE",
              "matches":len(rows),"cutoff":f["cutoff"],"selected_alpha":f["selected_alpha"],"training_matches":len(f["training_ids"]),
              "simulations_per_variant_per_match":a.simulations,"archive_sha256":digest(archive),
              "fold_report_sha256":digest(report),"metrics":metrics,"excluded":excluded,
              "scoring_scope":"ALL_BAT_RECONSTRUCTION_INDIRECT_RUN_OUT_APPROXIMATION",
              "prediction_scope":"NINE_EVENTS_CREDITED_DISMISSALS_PRIOR_FIELDING_PROXY",
              "contest_constraints_verified":False,"independent_confirmation":False}
        (out/(c+".json")).write_text(json.dumps({**meta,"rows":rows},indent=2,allow_nan=False))
        summary[c]=meta
        print(json.dumps({c:{k:v for k,v in meta.items() if k!="excluded"}}),flush=True)
    (out/"summary.json").write_text(json.dumps({"promotion":False,"competitions":summary},indent=2,allow_nan=False))
if __name__=="__main__":main()
