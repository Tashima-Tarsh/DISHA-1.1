"""Match identical player identities across short/full/wrapped PDF names.

Merge only strongly matching names with independently recovered equal relative
scores, and reject a merge if both tokens appear in any single XI. Never assign
unannounced players a zero score or infer identity from a common surname alone.
"""
import argparse
import json
import re
from pathlib import Path
import numpy as np
from replay_hero11_opponent_rank import relative_scores
from build_hero11_full_rank_calibration import counts

def compact(s):
    s=s.replace("\u00e2\u0080\u0099","'").replace("\u00e2\u20ac\u2122","'")
    return re.sub(r"[^a-z0-9]","",s.casefold())

def strong_name(a,b):
    a,b=sorted((a,b),key=len)
    if compact(a)==compact(b):return True
    sa,sb=a.split(),b.split()
    if len(sa)<2 or len(sb)<2 or len(sa[0])<3 or len(sa[-1])<4:return False
    return compact(b).startswith(compact(sa[0])) and compact(b).endswith(compact(sa[-1]))

def canonicalize(rank,roster,names,spots):
    n=len(names);parent=np.arange(n)
    # Relative scores come from equal-rank equations, not a model prediction.
    try:coef,fit=relative_scores(rank,roster,n,spots)
    except ValueError:return roster,names,[]
    if fit["tie_nullspace_dimension"]<2:return roster,names,[]
    def root(i):
        while i!=parent[i]:i=parent[i]
        return i
    aliases=[]
    for i in range(n):
        for j in range(i+1,n):
            if root(i)==root(j) or not strong_name(names[i],names[j]):continue
            if abs(coef[i]-coef[j])>1e-6:continue
            ai=np.flatnonzero(np.array([root(k)==root(i) for k in range(n)]))
            aj=np.flatnonzero(np.array([root(k)==root(j) for k in range(n)]))
            if (np.isin(roster,ai).any(1)&np.isin(roster,aj).any(1)).any():continue
            short,long=sorted([root(i),root(j)],key=lambda k:len(names[k]))
            parent[long]=short
            aliases.append({"alias":names[long],"canonical":names[short],"evidence":"STRONG_NAME_EQUAL_RANK_SCORE_NO_XI_COLLISION"})
    roots=np.array([root(i) for i in range(n)])
    distinct,remap=np.unique(roots,return_inverse=True)
    return remap[roster].astype(np.int16),[names[i] for i in distinct],aliases

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--input",required=True);ap.add_argument("--output",required=True)
    args=ap.parse_args();src=Path(args.input);dst=Path(args.output);dst.mkdir(parents=True,exist_ok=True)
    for path in sorted(src.glob("*.npz")):
        if path.name=="HEA_vs_STR.npz" and (src/"HEA_vs_STR.joined.npz").exists():continue
        name=path.stem.removesuffix(".joined")
        meta=json.loads((src/(path.stem+".json")).read_text())
        with np.load(path,allow_pickle=False) as a:
            r=a["rank"];spots=int(a["spots"]);z,players,aliases=canonicalize(r,a["roster"],a["players"].tolist(),spots)
        totals,hits=counts(r,z,spots)
        meta["original_player_tokens"]=meta["unique_player_tokens"]
        meta["unique_player_tokens"]=len(players);meta["identity_aliases"]=aliases
        np.savez_compressed(dst/f"{name}.npz",rank=r,roster=z,players=np.array(players),spots=spots,totals=totals,hits=hits)
        (dst/f"{name}.json").write_text(json.dumps(meta))
        print(name,"identity merges",len(aliases),"canonical tokens",len(players),flush=True)
if __name__=="__main__":main()

