"""Conservative register crosswalk for announced squad names."""
import csv,io,unicodedata
from collections import defaultdict,Counter

def normalized(name):
    return " ".join(unicodedata.normalize("NFKC",name).casefold().split())

def crosswalk(seed,people_csv,names_csv):
    index=defaultdict(set)
    for row in csv.DictReader(io.StringIO(people_csv)):
        for name in (row["name"],row["unique_name"]):
            index[normalized(name)].add(row["identifier"])
    for row in csv.DictReader(io.StringIO(names_csv)):
        index[normalized(row["name"])].add(row["identifier"])
    rows=[]
    for team in seed["teams"]:
        for name in team["announced_players"]:
            ids=sorted(index.get(normalized(name),set()))
            rows.append({"team":team["code"],"announced_name":name,
                         "candidate_ids":ids,"canonical_candidate_id":ids[0] if len(ids)==1 else None,
                         "status":"UNIQUE_REGISTER_NAME_CANDIDATE" if len(ids)==1 else "AMBIGUOUS" if ids else "UNRESOLVED",
                         "independent_identity_verified":False,"playing_xi_verified":False})
    return {"rows":rows,"counts":dict(Counter(row["status"] for row in rows))}
