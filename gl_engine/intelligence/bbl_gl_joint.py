"""Credit, role and side constrained joint-tail research optimizer.

All feasible XIs and ordered C/VC pairs are screened on proposal samples.
A bounded shortlist is evaluated on a disjoint selection block; a third block
reports the selected lineup without reuse for selection. This is not an exact
empirical-tail global optimum or a calibrated contest-rank model.
"""
from itertools import combinations,islice
from decimal import Decimal
from statistics import NormalDist
from .rank_walk_forward import cutoffs
import math
import numpy as np
from .lineup_research import credit_units, numeric, ROLES

def screening(spots, objective):
    if spots is None:
        return 1.645, None
    limits = cutoffs(spots)
    cutoff = limits.get(objective, 1)
    # Normal order statistic for screening only. Selection uses actual simulated ranks.
    return NormalDist().inv_cdf(max(.5, 1 - cutoff / (spots + 1))), cutoff


def _pair_ceiling(means, sums, variances, max_cross, z_tail):
    """Bound every ordered pair by maximizing each nonnegative-weight term separately."""
    peak = means.max(1)
    variance = (sums.sum(1) + (2*sums + variances).max(1)
                + (sums + .25*variances).max(1) + max_cross)
    return means.sum(1) + peak + .5*peak + z_tail*np.sqrt(np.maximum(variance, 0))


def scenario_candidates(proposal, eligible, cr, side, roles, limits, cap,
                        minimum, maximum, targets, c_ok, v_ok, budget):
    """Protect high-scoring joint outcomes before the mean/variance filter."""
    # Bound work on long batch runs. Include the best available player of each required role.
    width = min(len(eligible), 14)
    combos = np.array(list(combinations(range(width), 11)))
    for index in np.linspace(0, len(proposal)-1, min(len(proposal), budget), dtype=int):
        points = proposal[index]
        order = sorted(eligible, key=lambda j: (-points[j], j))
        required = [j for k,role in enumerate(ROLES)
                    for j in [i for i in order if roles[i]==k][:limits[role][0]]]
        pool = list(dict.fromkeys(required + order))[:width]
        z = np.array(pool)[combos]
        cost = cr[z].sum(1)
        split = side[z].sum(1)
        valid = (split >= 11-cap) & (split <= cap)
        valid &= np.isin(cost, targets) if targets else (cost >= minimum) & (cost <= maximum)
        for k,role in enumerate(ROLES):
            count = (roles[z] == k).sum(1)
            lo,hi = limits[role]
            valid &= (count >= lo) & (count <= hi)
        z = z[valid]
        if not len(z):
            continue
        # With distinct C/VC the optimum uses one of the two best permitted captains.
        base = points[z].sum(1)
        cw = np.where(c_ok[z], points[z], -np.inf)
        vw = np.where(v_ok[z], points[z], -np.inf)
        best = None
        ix = np.arange(len(z))
        for _ in range(2):
            c = cw.argmax(1)
            v = np.where(np.arange(11) == c[:,None], -np.inf, vw).argmax(1)
            score = base + cw[ix,c] + .5*vw[ix,v]
            score[c == v] = -np.inf
            j = score.argmax()
            if np.isfinite(score[j]) and (best is None or score[j] > best[0]):
                best = (score[j], tuple(sorted(map(int,z[j]))), int(z[j,c[j]]), int(z[j,v[j]]))
            cw[ix,c] = -np.inf
        if best is not None:
            yield best[1:]


def optimize_joint(samples,ids,pool,rules,*,shortlist=200,allow_missing_ownership=False,credit_policy="BBL_LEGACY",contest_simulation=None,objective="sole_first",scenario_intelligence=None,include_hidden_gems=False, portfolio_spots=None, target_winning_score=None, compare_portfolio=None, bbl=False):
    if scenario_intelligence is not None and (not isinstance(scenario_intelligence, dict) or scenario_intelligence.get("calibrated") is not False):
        raise ValueError("Scenario intelligence must be explicitly uncalibrated")
    scenario_multiplier = np.ones(len(ids))
    if scenario_intelligence is not None:
        for index, pid in enumerate(ids):
            count = scenario_intelligence.get("player_opportunities", {}).get(pid, {}).get("scenario_count", 0)
            scenario_multiplier[index] = 1 + min(count, 5) * .01
    if objective not in ("sole_first", "shared_first", "top_5", "top_10", "top_100", "top_003_percent"):
        raise ValueError("Unknown modeled rank objective")
    if objective not in ("sole_first", "top_5"):
        if contest_simulation is None:
            raise ValueError("Selected rank objective requires a generated contest field")
    ids=list(ids);x=np.asarray(samples,float);n=len(ids)
    if not 22<=n<=24 or len(set(ids))!=n or x.ndim!=2 or x.shape[1]!=n or len(x)<24 or not np.isfinite(x).all():
        raise ValueError("Require aligned 22-24 participant joint samples and at least 24 trajectories")
    if not isinstance(pool,list) or len(pool)!=n or not isinstance(rules,dict):
        raise ValueError("Exact participant pool and contest rules required")
    if type(shortlist)!=int or not 1<=shortlist<=400:raise ValueError("Shortlist must be 1-400 per credit target")
    if type(allow_missing_ownership)!=bool:raise ValueError("Invalid ownership policy")
    if credit_policy not in ("BBL_LEGACY","EXPLICIT"):
        raise ValueError("Unknown credit policy")
    required={"source","credit_budget","role_limits","max_per_side"}
    optional={"max_captain_ownership","max_vice_ownership"}
    if credit_policy=="BBL_LEGACY":
        required.add("exact_credit_targets")
    else:
        required.update(("captain_multiplier","vice_multiplier"))
        optional.update(("exact_credit_targets","min_credits","max_credits"))
    if not required<=set(rules) or set(rules)-required-optional or not isinstance(rules["source"],str) or not rules["source"].strip():
        raise ValueError("Explicit sourced contest rules required")
    budget=credit_units(rules["credit_budget"])
    if budget<=0:raise ValueError("Positive credit budget required")
    if credit_policy=="EXPLICIT":
        if numeric(rules["captain_multiplier"],"captain multiplier",1,5)!=2 or numeric(rules["vice_multiplier"],"vice multiplier",1,5)!=1.5:
            raise ValueError("This joint engine supports explicitly sourced 2x/1.5x multipliers only")
    targets=None
    if "exact_credit_targets" in rules:
        if "min_credits" in rules or "max_credits" in rules:
            raise ValueError("Use exact credit targets or a credit interval, not both")
        raw=rules["exact_credit_targets"]
        if not isinstance(raw,list) or not 1<=len(raw)<=20:
            raise ValueError("Require 1-20 explicit exact credit targets")
        targets=sorted(set(credit_units(v) for v in raw))
        if any(v<=0 or v>budget for v in targets):
            raise ValueError("Exact credit targets must be positive and within budget")
        if credit_policy=="BBL_LEGACY" and any(v not in (8250,8350) for v in targets):
            raise ValueError("Exact credit targets must be 82.5/83.5 and within budget")
        minimum,maximum=targets[0],targets[-1]
    else:
        minimum=credit_units(rules.get("min_credits",0))
        maximum=credit_units(rules.get("max_credits",rules["credit_budget"]))
        if not 0<=minimum<=maximum<=budget:
            raise ValueError("Credit interval must be within budget")
    valid_caps=(6,7) if credit_policy=="BBL_LEGACY" else range(6,12)
    if type(rules["max_per_side"])!=int or rules["max_per_side"] not in valid_caps:
        raise ValueError("Invalid explicit maximum players per side")
    cap=rules["max_per_side"];limits=rules["role_limits"]
    if set(limits)!=set(ROLES) or any(not isinstance(v,list) or len(v)!=2 or any(type(j)!=int for j in v) or not 0<=v[0]<=v[1]<=11 for v in limits.values()):
        raise ValueError("Explicit role bounds required")
    by={p.get("id"):p for p in pool}
    if len(by)!=n or set(by)!=set(ids):raise ValueError("Pool must exactly match sample identity order")
    rows=[by[i] for i in ids];missing=[]
    fields={"id","name","side","role","credits","ownership","captain_ownership","vice_ownership","eligible","source"}
    for p in rows:
        if set(p)!=fields or p["role"] not in ROLES or p["side"] not in ("A","B") or type(p["eligible"])!=bool or not isinstance(p["source"],str) or not p["source"].strip():
            raise ValueError("Incomplete player role/credit/eligibility evidence")
        if not isinstance(p["name"],str) or not p["name"].strip() or not 10<=credit_units(p["credits"])<=5000:raise ValueError("Invalid player name/credit")
        for k in ("ownership","captain_ownership","vice_ownership"):
            if p[k] is None:
                if p["eligible"]:missing.append({"id":p["id"],"field":k})
            else:numeric(p[k],k,0,100)
    if missing and not allow_missing_ownership:raise ValueError("Separate player, captain and vice ownership required")
    ownership_mass={}
    for field,expected in (("ownership",1100.),("captain_ownership",100.),("vice_ownership",100.)):
        known=[float(p[field]) for p in rows if p[field] is not None]
        total=math.fsum(known)
        ownership_mass[field]={"observed_sum":total,"expected_sum":expected,"missing_rows":n-len(known),
            "within_rounding_tolerance":len(known)==n and abs(total-expected)<=0.5}
    ownership_mass_audit={"status":"MARGINAL_TOTALS_CONSISTENT_NOT_FIELD_VALIDATED" if all(v["within_rounding_tolerance"] for v in ownership_mass.values()) else "INCOMPLETE_OR_INCONSISTENT_MARGINALS",
        "scope":"caller participant pool; not proof of complete contest snapshot","fields":ownership_mass}
    cr=np.array([credit_units(p["credits"]) for p in rows]);side=np.array([p["side"]=="A" for p in rows]);roles=np.array([ROLES.index(p["role"]) for p in rows])
    eligible=np.flatnonzero([p["eligible"] for p in rows]).tolist()
    if len(eligible)<11:raise ValueError("Insufficient platform-eligible participants")
    if portfolio_spots is not None:
        if type(portfolio_spots) is not int or not 2 <= portfolio_spots <= 10_000_000:
            raise ValueError("Supply contest size between 2 and 10000000")
        if contest_simulation is not None and portfolio_spots != contest_simulation.get("spots"):
            raise ValueError("Portfolio and simulation contest sizes must match")
        if n != 22 or len(eligible) != 22 or missing:
            raise ValueError("Portfolio requires 22 eligible players and complete ownership")
    if target_winning_score is not None:
        if (type(target_winning_score) not in (int, float) or not 0 < target_winning_score <= 1_000_000
                or len(x) - 2 * (len(x) // 3) < 20):
            raise ValueError("Positive score threshold and 20 held-out scores required")
    # Ownership percentages are separate observations, not fantasy points.
    # Respect explicit C/VC caps and break equal scores by lower observed
    # captain, vice and total player ownership. Missing evidence cannot win a tie.
    own=np.array([float(p["ownership"]) if p["ownership"] is not None else np.inf for p in rows])
    co=np.array([float(p["captain_ownership"]) if p["captain_ownership"] is not None else np.inf for p in rows])
    vo=np.array([float(p["vice_ownership"]) if p["vice_ownership"] is not None else np.inf for p in rows])
    def ownership_key(xi,c,v):
        return (float(co[c]),float(vo[v]),float(own[list(xi)].sum()))
    c_ok=np.ones(n,bool);v_ok=np.ones(n,bool)
    for key,field,mask in (("max_captain_ownership","captain_ownership",c_ok),("max_vice_ownership","vice_ownership",v_ok)):
        if key in rules:
            lim=numeric(rules[key],key,0,100);mask[:]=[p[field] is not None and p[field]<=lim for p in rows]
    spots = portfolio_spots
    if contest_simulation is not None:
        from .generated_contest import config
        spots, _ = config(contest_simulation)
    z_tail, cutoff = screening(spots, objective)
    # Three nonoverlapping scenario blocks; all selection decisions precede audit.
    k=len(x)//3;proposal=x[:k];selection=x[k:2*k];audit=x[2*k:]
    mu=proposal.mean(0)*scenario_multiplier;cov=np.cov(proposal,rowvar=False);diag=np.diag(cov)
    ci,vi=np.where(~np.eye(11,dtype=bool))
    groups=targets if targets is not None else [None]
    counts={str(t/100):0 for t in (targets or [])};pairs=0;best={t:[] for t in groups}
    max_cross = cov[~np.eye(n, dtype=bool)].max()
    pruned = 0
    itr=combinations(eligible,11)
    while True:
        block=list(islice(itr,20000))
        if not block:break
        z=np.array(block,dtype=np.int16);cost=cr[z].sum(1);split=side[z].sum(1)
        credit_ok=np.isin(cost,targets) if targets is not None else (cost>=minimum)&(cost<=maximum)
        good=credit_ok&(split>=11-cap)&(split<=cap)
        for j,role in enumerate(ROLES):
            v=(roles[z]==j).sum(1);lo,hi=limits[role];good&=(v>=lo)&(v<=hi)
        z=z[good];cost=cost[good]
        for value,count in zip(*np.unique(cost,return_counts=True)):
            key=str(int(value)/100)
            counts[key]=counts.get(key,0)+int(count)
        for t in groups:
            q=z if t is None else z[cost==t]
            if not len(q):continue
            means = mu[q]
            sums = cov[q[:,:,None],q[:,None,:]].sum(2)
            if len(best[t]) == shortlist:
                # Keep boundary ties for ownership ordering. The retained floor
                # can only increase as more blocks arrive.
                ceiling = _pair_ceiling(means, sums, diag[q], max_cross, z_tail)
                keep = ceiling >= np.nextafter(best[t][-1][0], -np.inf)
                dropped = q[~keep]
                c, v = c_ok[dropped], v_ok[dropped]
                pruned += int((c.sum(1)*v.sum(1) - (c & v).sum(1)).sum())
                if not keep.any():
                    continue
                q, means, sums = q[keep], means[keep], sums[keep]
            a=q[:,ci];b=q[:,vi]
            valid=c_ok[a]&v_ok[b];pairs+=int(valid.sum())
            mean=means.sum(1)
            var=sums.sum(1)[:,None]+2*sums[:,ci]+sums[:,vi]+diag[a]+.25*diag[b]+cov[a,b]
            score=mean[:,None]+mu[a]+.5*mu[b]+z_tail*np.sqrt(np.maximum(var,0))
            score[~valid]=-np.inf
            flat=score.ravel();goodidx=np.flatnonzero(np.isfinite(flat))
            if not len(goodidx):continue
            take=min(shortlist,len(goodidx))
            # Include exact boundary ties before deterministic observed-ownership
            # ordering; argpartition alone chooses an arbitrary tied subset.
            threshold=float(np.partition(flat[goodidx],-take)[-take])
            above=goodidx[flat[goodidx]>threshold]
            equal=goodidx[flat[goodidx]==threshold]
            remaining=take-len(above)
            if len(equal)>remaining:
                er=equal//110;ep=equal%110
                order=np.lexsort((equal, own[q].sum(1)[er], vo[b[er,ep]], co[a[er,ep]]))
                equal=equal[order[:remaining]]
            top=np.concatenate((above,equal))
            for j in top:
                row,pair=divmod(int(j),110)
                xi=tuple(map(int,q[row]));cidx=int(a[row,pair]);vidx=int(b[row,pair])
                best[t].append((float(flat[j]),xi,cidx,vidx,ownership_key(xi,cidx,vidx)))
            best[t]=sorted(best[t],key=lambda a:(-a[0],a[4],a[1],a[2],a[3]))[:shortlist]
    candidates=[(int(cr[list(v[1])].sum()),*v) for group in groups for v in best[group]]
    if not candidates:raise ValueError("No feasible XI and C/VC under supplied credit constraints")
    before = len(candidates)
    seen = {(item[2],item[3],item[4]) for item in candidates}
    extremes = None
    scenarios = proposal
    if bbl and contest_simulation and "hero11_match_date" in contest_simulation:
        from .hero11_predictions import extreme_profile
        extremes = extreme_profile(rows, contest_simulation["hero11_match_date"], proposal)
        if extremes:
            chances = {p["id"]:p["event_estimate"] for p in extremes["players"]}
            ceiling = np.quantile(proposal,.95,axis=0)
            # Extra proposals only. Never change simulated scores or audit outcomes.
            boosts = []
            for j in sorted(eligible,key=lambda i: -(chances.get(ids[i]) or 0))[:5]:
                if chances.get(ids[j]):
                    stress = mu.copy()
                    stress[j] = max(mu[j],ceiling[j])
                    boosts.append(stress)
            if boosts:
                scenarios = np.vstack([proposal,boosts])
    for xi,c,v in scenario_candidates(scenarios,eligible,cr,side,roles,limits,cap,
                                      minimum,maximum,targets,c_ok,v_ok,shortlist):
        if (xi,c,v) in seen:
            continue
        seen.add((xi,c,v))
        w = np.zeros(n)
        w[list(xi)] = 1
        w[c],w[v] = 2,1.5
        proxy = float(mu@w + z_tail*math.sqrt(max(0,w@cov@w)))
        candidates.append((int(cr[list(xi)].sum()),proxy,xi,c,v,ownership_key(xi,c,v)))
    pairs += pruned
    screen = {"pairs_pruned_by_bound":pruned,"spots":spots,"target_cutoff":cutoff,"screening_z":z_tail,
              "proxy_candidates":before,"extra_scenario_candidates":len(candidates)-before}
    if compare_portfolio is not None:
        from .field_portfolio import compare
        if contest_simulation is None or portfolio_spots is not None or target_winning_score is not None or include_hidden_gems:
            raise ValueError("Portfolio comparison requires a generated field without legacy extras")
        field_request = {**contest_simulation, "allow_missing_ownership": contest_simulation.get("allow_missing_ownership", allow_missing_ownership)}
        comparison = compare(rows, rules, field_request, candidates, selection, audit,
                       compare_portfolio, pairs, ownership_mass_audit)
        comparison["screening"] = screen
        comparison["extreme_performance"] = extremes
        return comparison
    selection_scores = np.array([selection[:, list(xi)].sum(1) + selection[:, c] + .5*selection[:, v]
                                 for _, _, xi, c, v, _ in candidates])
    generated=None
    historical_rank=None
    full_rank=None
    empirical_objective=None
    transport=None
    if contest_simulation is not None:
        from .generated_contest import clone_scores, clone_model_version, rank_scores, pair_shares, generate_fields, report as modeled_report
        field_request={**contest_simulation,"allow_missing_ownership":contest_simulation.get("allow_missing_ownership",allow_missing_ownership)}
        generated=generate_fields(rows,rules,field_request)
        selection_field,audit_field,legal_count,supported_count=generated
        ranks, sole = selection_field.shortlist_ranks(selection, selection_scores)
        clone = clone_scores(rows, candidates, field_request, selection_field)
        historical_rank = rank_scores(rows,candidates,field_request,selection_field)
        from .opponent_rank_calibration import candidate_scores, objective_score, for_candidate, transport_cutoff, rank_transports
        full_rank = candidate_scores(rows,candidates,field_request,selection_field)
        empirical_objective = objective_score(full_rank,objective)
        transport=transport_cutoff(field_request,objective) if full_rank is not None else None
        copies = [selection_field.duplicate_count(xi, c, v) for _, _, xi, c, v, _ in candidates]
    evaluated=[]
    for i, (t,proxy,xi,c,v,tie_key) in enumerate(candidates):
        w=np.zeros(n);w[list(xi)]=1;w[c]=2;w[v]=1.5
        score=float(np.quantile(selection_scores[i],.95))
        rank_key = ()
        if generated is not None:
            wins = int(sole[i].sum())
            first = int((ranks[i] == 1).sum())
            hits = wins if objective == "sole_first" else int((ranks[i] <= cutoff).sum())
            rank_key = (-hits, -wins, -first, -int((ranks[i] <= 5).sum()),
                        copies[i], float(ranks[i].mean()), float(clone[i]) if clone is not None else 0.,
                        -float(historical_rank["top10"][i]) if historical_rank is not None else 0.,
                        -float(historical_rank["top100"][i]) if historical_rank is not None else 0.)
        evaluated.append((score,t,xi,c,v,tie_key,proxy,w,rank_key))
    # Actual rank-distribution evidence comes immediately after modeled objective
    # hits, before auxiliary clone, mean-rank or legacy case-control scores.
    candidate_index={(item[2],item[3],item[4]):i for i,item in enumerate(candidates)}
    def selection_key(a):
        key=a[8]
        empirical=-float(empirical_objective[candidate_index[(a[2],a[3],a[4])]]) if empirical_objective is not None else 0.
        i=candidate_index[(a[2],a[3],a[4])]
        corrected=-int((ranks[i]<=transport["historical_modeled_equivalent_cutoff"]).sum()) if transport is not None else 0
        return (key[:1],corrected,empirical,key[1:],-a[0],a[5],a[1],a[2],a[3],a[4])
    evaluated.sort(key=selection_key)
    score,t,xi,c,v,tie_key,proxy,w,_=evaluated[0]
    totals=audit[:,list(xi)].sum(1)+audit[:,c]+.5*audit[:,v]
    # Independently recompute exact constraints on returned selection.
    assert len(xi)==len(set(xi))==11 and c!=v and c in xi and v in xi and int(cr[list(xi)].sum())==t
    assert (t in targets) if targets is not None else (minimum<=t<=maximum)
    assert 11-cap<=int(side[list(xi)].sum())<=cap
    for j,role in enumerate(ROLES):assert limits[role][0]<=int((roles[list(xi)]==j).sum())<=limits[role][1]
    chosen=[{**rows[i],"captain":i==c,"vice_captain":i==v} for i in xi]
    # Descriptive profiles on the audit block, never reused for lineup selection.
    maxima=audit.max(axis=1,keepdims=True)
    top=(audit==maxima)
    top_share=(top/top.sum(axis=1,keepdims=True)).mean(axis=0)
    q=np.quantile(audit,[.1,.5,.9,.95],axis=0)
    profiles=[{"id":p["id"],"role":p["role"],"side":p["side"],"credits":p["credits"],
               "ownership":p["ownership"],"captain_ownership":p["captain_ownership"],"vice_ownership":p["vice_ownership"],
               "p10":float(q[0,j]),"p50":float(q[1,j]),"p90":float(q[2,j]),"p95":float(q[3,j]),
               "top_score_share":float(top_share[j]),"eligible":p["eligible"],"source":p["source"]}
              for j,p in enumerate(rows)]
    result={"status":"CONSTRAINT_VERIFIED_RESEARCH_LINEUP" if not missing else "OWNERSHIP_INCOMPLETE_DIAGNOSTIC_ONLY",
        "credit_policy":credit_policy,"player_score_profiles":profiles,
        "profile_scope":"AUDIT_SCENARIOS_ONLY_NOT_HISTORICAL_WINNER_OR_CALIBRATED_PREDICTION",
        "research_only":True,"players":chosen,"captain":ids[c],"vice_captain":ids[v],"credits":t/100,
        "side_counts":{"A":int(side[list(xi)].sum()),"B":11-int(side[list(xi)].sum())},
        "feasible_xis_by_credits":counts,"ordered_pairs_screened":pairs,"shortlisted_pairs":len(candidates),
        "scenario_blocks":{"proposal":len(proposal),"selection":len(selection),"audit":len(audit)},
        "audit_mean":float(totals.mean()),"audit_quantiles":np.quantile(totals,[.5,.75,.9,.95,.99]).tolist(),
        "selection_objective":score,"screening":screen,"selected_objective":objective,"objective_metadata":{"rank_band":objective,"cutoff":cutoff if cutoff is not None else {"top_5":5}.get(objective,1)},"ownership_bonus":0.0,"ownership_tiebreak":{"captain":None if not math.isfinite(tie_key[0]) else tie_key[0],"vice":None if not math.isfinite(tie_key[1]) else tie_key[1],"total_player":None if not math.isfinite(tie_key[2]) else tie_key[2]},"ownership_missing":missing,"ownership_mass_audit":ownership_mass_audit,
        "constraints_verified":True,"platform_evidence_status":"CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED",
        "guaranteed_unique":False,"rank_probability":None,"promotion":False,
        "objective":"Joint scenario and normal-tail screening; shortlist empirical P95 in fantasy points; observed C/VC and total ownership only break equal scores; holdout diagnostics only",
        "limitations":["Bounded shortlist, not global empirical optimum","Joint scenario holdout is not independent match evidence","Missing ownership is not imputed; explicit diagnostic mode only","Historical opponent field calibration is conditional only; no prospective rank guarantee"]}
    if generated is not None:
        result["extreme_performance"] = extremes
        result["modeled_rank_estimate"]=modeled_report(audit_field,None,totals,xi,c,v,rows,
                                                        contest_simulation,legal_count,supported_count,player_samples=audit,
                                                        rank_transports=rank_transports(field_request) if full_rank is not None else None)
        # Best shortlisted XI per ordered pair. No audit results enter this ranking.
        pairs_seen = set()
        alternatives = []
        for p95, _, roster, captain, vice, _, _, _, key in evaluated:
            if (captain, vice) in pairs_seen:
                continue
            pairs_seen.add((captain, vice))
            alternatives.append(dict(captain=ids[captain], vice_captain=ids[vice],
                                     captain_name=rows[captain]["name"], vice_name=rows[vice]["name"],
                                     xi=[ids[j] for j in roster], objective_hits=-key[0],
                                     sole_first=-key[1], exact_opponent_copies=key[4],
                                     mean_rank=key[5], clone_score=key[6] if clone is not None else None,
                                     historical_top10_logit=-key[7] if historical_rank is not None else None,
                                     historical_top100_logit=-key[8] if historical_rank is not None else None, p95=p95))
            if len(alternatives) == 10:
                break
        if transport is not None:
            result["empirical_rank_transport"]={**transport,"selection_hits":int((ranks[candidate_index[(xi,c,v)]]<=transport["historical_modeled_equivalent_cutoff"]).sum())}
        if full_rank is not None:
            result["empirical_opponent_rank"]=for_candidate(full_rank,candidate_index[(xi,c,v)],field_request["spots"])
            for alt in alternatives:
                roster=tuple(ids.index(i) for i in alt["xi"])
                pair=(roster,ids.index(alt["captain"]),ids.index(alt["vice_captain"]))
                alt["empirical_opponent_rank"]=for_candidate(full_rank,candidate_index[pair],field_request["spots"])
        result["cvc_shortlist"] = dict(scope="SELECTION_ONLY_SYNTHETIC", scenarios=len(selection),
                                       objective=objective, pairs=alternatives,
                                       clone_tiebreak=clone_model_version(contest_simulation) if clone is not None else None,
                                       rank_tiebreak="v3_marginal_7feat_refit_21contests" if historical_rank is not None else None,
                                       historical_score_scope="CASE_CONTROL_CLASSIFIER_LOGIT_NOT_RANK_PROBABILITY",
                                       empirical_rank_objective="FULL_POPULATION_RANK_CDF" if empirical_objective is not None else None,
                                       ownership_score_source="OBSERVED_PLUS_EXPLICITLY_ALLOWED_ESTIMATES" if field_request.get("allow_missing_ownership") else "SUPPLIED_MARGINALS")
        result["contest_field_status"]="MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED"
        result["objective"]="Joint scenario and normal-tail screening; shortlist ranked by modeled objective, validated full-population historical opponent rank CDF, sole-first, first including ties, top-5, fewer exact selection-field copies, mean rank, optional clone and historical association scores, and then empirical P95; independent audit scenarios and field"
        result["objective_metadata"]["selected_objective"]=objective
    if scenario_intelligence is not None:
        result["scenario_intelligence"] = scenario_intelligence
        result["scenario_opportunity_applied"] = True
        result["scenario_opportunity_multiplier"] = scenario_multiplier.tolist()
    if portfolio_spots is not None:
        from .gl_strategy import run_full_gl_strategy
        from .hidden_gems import optimize_gl_portfolio
        # The stored ID order is not a batting order. Use only order-independent scenarios.
        result["gl_strategy"] = run_full_gl_strategy(
            selection[:512], ids, [dict(row, team=row["side"]) for row in rows],
            rules=rules, min_credits=minimum/100, max_credits=maximum/100,
            scenario_quotas={"BALANCED": 1, "HIGH_SCORING": 1, "LOW_SCORING_GRIND": 1})
        # Reserve audit trajectories for evaluation. Bound the synchronous search.
        result["gl_portfolio"] = optimize_gl_portfolio(
            ids, selection[:512], rows, rules=rules, contest_size=portfolio_spots, n_candidates=128)
    if target_winning_score is not None:
        from .hidden_gems import estimate_rank1_importance_sampling
        result["score_tail"] = estimate_rank1_importance_sampling(totals, target_winning_score)
    if type(include_hidden_gems) is not bool:
        raise ValueError("Hidden Gem reporting policy must be boolean")
    if include_hidden_gems:
        from .hidden_gems import analyze, cvc_metrics, optimize_hidden_cvc
        if n != 22 or not all(row["eligible"] for row in rows):
            raise ValueError("Hidden Gem reporting requires a 22-player fully eligible pool")
        lineup_ids = [ids[i] for i in xi]
        field_obj = generated[1] if generated is not None else None
        result["hidden_gems"] = analyze(ids, audit, rows)
        result["cvc_metrics"] = cvc_metrics(ids, audit, rows,
            lineup=lineup_ids, captain=ids[c], vice_captain=ids[v],
            field=field_obj)
        result["hidden_cvc_candidates"] = optimize_hidden_cvc(ids, selection, rows,
            lineup=lineup_ids, field=generated[0] if generated is not None else None, limit=3,
            allowed_captains={ids[j] for j in np.flatnonzero(c_ok)},
            allowed_vices={ids[j] for j in np.flatnonzero(v_ok)})
        result["hidden_cvc_scope"] = "SELECTION_ONLY"
        from .elimination_engine import run_elimination_audit_for_lineup
        elim = run_elimination_audit_for_lineup(rows, result["hidden_gems"], set(lineup_ids), ids[c], ids[v])
        if elim is not None:
            result["elimination_ledger"] = elim
    from .cvc_portfolio_guard import (
        audit_portfolio_cvc_anchors,
        estimate_joint_cvc_probability,
        flag_stale_pretoss_ownership,
        format_locked_entry_card,
        score_team_duplication_v3,
    )
    result["locked_entry_card"] = format_locked_entry_card({
        "label": objective.upper(),
        "captain": rows[c]["name"],
        "vc": rows[v]["name"],
        "players": [rows[i]["name"] for i in xi],
        "roles_map": {rows[i]["name"]: rows[i]["role"] for i in xi},
    })
    stale_rows = [
        {"name": p["name"], "sel_pct": float(p["ownership"]), "confirmed_xi": bool(p["eligible"]), "ownership_captured_post_toss": False}
        for p in rows if p["ownership"] is not None
    ]
    result["stale_ownership_audit"] = flag_stale_pretoss_ownership(stale_rows)
    if all(rows[i]["ownership"] is not None for i in xi) and rows[c]["captain_ownership"] is not None and rows[v]["vice_ownership"] is not None:
        _c_p = float(rows[c]["captain_ownership"]) / 100.0
        _v_p = float(rows[v]["vice_ownership"]) / 100.0
        _sels = [float(rows[i]["ownership"]) / 100.0 for i in xi]
        _spots = int(portfolio_spots or (contest_simulation or {}).get("spots") or 200000)
        pair_probability = float(pair_shares(selection_field)[c,v]) if generated is not None else None
        result["joint_cvc_crowding"] = estimate_joint_cvc_probability(_c_p, _v_p, modeled_pair_prob=pair_probability)
        if contest_simulation and contest_simulation.get("hero11_match_date","") > "2026-12-29" and 116511 <= _spots <= 592912:
            result["duplication_model_v3"] = score_team_duplication_v3(
                _c_p, _v_p, sum(_sels) / 11.0,
                sum(1 for _s in _sels if _s < 0.20),
                sum(1 for _s in _sels if _s < 0.10),
                sum(1 for _s in _sels if _s >= 0.70),
                _spots, modeled_pair_prob=pair_probability,
            )
        _id2name = {p["id"]: p["name"] for p in rows}; _top_ceil = [_id2name[p["id"]] for p in sorted(profiles, key=lambda r: -r["p95"])[:2]]
        _c_map = {p["name"]: float(p["captain_ownership"]) for p in rows if p["captain_ownership"] is not None}
        _v_map = {p["name"]: float(p["vice_ownership"]) for p in rows if p["vice_ownership"] is not None}
        result["portfolio_cvc_anchor_check"] = audit_portfolio_cvc_anchors(
            [{"label": "PRIMARY", "captain": rows[c]["name"], "vc": rows[v]["name"]}],
            _top_ceil, _v_map, _c_map,
        )
    return result


def optimize_matchday(report, samples, contest, *, contest_simulation=None, allow_missing_ownership=False, objective="sole_first", scenario_intelligence=None, include_hidden_gems=False, portfolio_spots=None, target_winning_score=None):
    """Reuse the joint engine only on a ledger-audited, role-bound T20/ODI report.

    The pool supplies explicit platform observations; none are inferred from
    player popularity or a missing entry. Generic reports have exactly 22
    participants and do not model IPL impact replacements or BBL substitutions.
    """
    if not isinstance(report,dict) or report.get("research_only") is not True:
        raise ValueError("Research-only matchday report required")
    if report.get("format") not in ("T20","IT20","ODI"):
        raise ValueError("Joint matchday supports T20/IT20/ODI only")
    if type(allow_missing_ownership) is not bool:
        raise ValueError("Invalid ownership policy")
    if not isinstance(contest,dict) or set(contest)!={"pool","rules"}:
        raise ValueError("Explicit contest pool and rules required")
    ids=report.get("player_ids",[])
    n=report.get("n_sims")
    x=np.asarray(samples,dtype=float)
    if (type(n)!=int or n<24 or report.get("audited_innings")!=2*n
            or len(ids)!=22 or len(set(ids))!=22 or x.shape!=(n,22)
            or not np.isfinite(x).all()):
        raise ValueError("Require at least 24 aligned, ledger-audited 22-player draws")
    roster=report.get("players")
    if not isinstance(roster,list) or len(roster)!=22 or any(not isinstance(p,dict) for p in roster):
        raise ValueError("Matchday roster with sourced roles required")
    by={p.get("id"):p for p in roster}
    if set(by)!=set(ids) or any(p.get("role") not in ROLES or p.get("side") not in ("A","B") for p in roster):
        raise ValueError("Matchday roster identity, side and role required")
    pool=contest["pool"]
    if not isinstance(pool,list) or len(pool)!=22 or any(not isinstance(p,dict) for p in pool):
        raise ValueError("Exactly 22 platform participant records required")
    if {p.get("id") for p in pool}!=set(ids):
        raise ValueError("Pool must match matchday roster IDs")
    for p in pool:
        known=by[p["id"]]
        if p.get("side")!=known["side"] or p.get("role")!=known["role"]:
            raise ValueError("Pool side or role contradicts matchday evidence")
    result=optimize_joint(x,ids,pool,contest["rules"],bbl=report.get("competition") in ("Big Bash League","BBL"),credit_policy="EXPLICIT",contest_simulation=contest_simulation,allow_missing_ownership=allow_missing_ownership,objective=objective,scenario_intelligence=scenario_intelligence if scenario_intelligence is not None else report.get("scenario_intelligence"),include_hidden_gems=include_hidden_gems,portfolio_spots=portfolio_spots,target_winning_score=target_winning_score)
    result.update(format=report["format"],competition=report.get("competition"),
                  match_id=report.get("match_id"),audited_innings=report["audited_innings"])
    return result
