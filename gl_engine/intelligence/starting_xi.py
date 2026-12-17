"""Reconstruct source-listed starting XIs by reversing recorded match replacements.

Replacement events are post-match evidence: actual incoming players must not
be passed into a pre-match predictor as known future substitutions.
"""
def reconstruct_starting_xi(document):
    info=document["info"]
    teams=info["teams"]
    if len(teams)!=2 or len(set(teams))!=2 or set(info["players"])!=set(teams):
        raise ValueError("Invalid teams")
    registry=info["registry"]["people"]
    pools={t:list(info["players"][t]) for t in teams}
    if any(len(p)!=len(set(p)) or any(n not in registry for n in p) for p in pools.values()):
        raise ValueError("Invalid source-listed participants")
    changes=[]
    incoming={t:set() for t in teams}
    for index,inn in enumerate(document["innings"]):
        for over in inn.get("overs",[]):
            for sequence,row in enumerate(over.get("deliveries",[])):
                for r in row.get("replacements",{}).get("match",[]):
                    t=r["team"];a=r["in"];b=r["out"]
                    if t not in pools or a==b or a not in pools[t] or b not in pools[t]:
                        raise ValueError("Replacement membership mismatch")
                    if a in incoming[t]:
                        raise ValueError("Repeated incoming player requires separate review")
                    incoming[t].add(a)
                    changes.append({"team":t,"in":registry[a],"out":registry[b],
                                    "reason":r.get("reason","unknown"),"innings":index+1,
                                    "over":over["over"],"delivery_index":sequence})
    starters={t:set(pools[t])-incoming[t] for t in teams}
    if any(len(x)!=11 for x in starters.values()):
        raise ValueError("Cannot recover eleven starters from replacement records")
    active={t:{registry[n] for n in starters[t]} for t in teams}
    initial={t:sorted(x) for t,x in active.items()}
    all_ids=[registry[n] for t in teams for n in pools[t]]
    if len(set(all_ids))!=len(all_ids):
        raise ValueError("Duplicate canonical identity")
    for r in changes:
        t=r["team"]
        if r["out"] not in active[t] or r["in"] in active[t]:
            raise ValueError("Inconsistent replacement chain")
        active[t].remove(r["out"]);active[t].add(r["in"])
    return {"starting_xi":initial,"final_active_xi":{t:sorted(x) for t,x in active.items()},
            "source_participants":{t:sorted(registry[n] for n in pools[t]) for t in teams},
            "replacements":changes,
            "evidence_status":"RETROSPECTIVE_SOURCE_RECONSTRUCTION_NOT_INDEPENDENT_PREMATCH_SNAPSHOT"}
