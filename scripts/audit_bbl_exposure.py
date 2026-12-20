"""Conservative BBL exposure audit; archive membership is not proof of training use.
No candidate prediction or outcome evaluation is performed."""
import argparse, collections, csv, hashlib, json, pathlib, sqlite3, zipfile
from datetime import date

def sha(raw): return hashlib.sha256(raw).hexdigest()
def records(path):
    p=pathlib.Path(path)
    if p.is_dir():
        for f in sorted(p.glob("*.json")):
            if f.stem.isdecimal(): yield f.stem,f.read_bytes()
    else:
        with zipfile.ZipFile(p) as z:
            for name in sorted(z.namelist()):
                if pathlib.PurePosixPath(name).suffix==".json" and pathlib.PurePosixPath(name).stem.isdecimal():
                    yield pathlib.PurePosixPath(name).stem,z.read(name)
def match(raw, mid):
    d=json.loads(raw); i=d["info"]
    if i.get("event",{}).get("name")!="Big Bash League" or i.get("gender")!="male":return None
    dates=i["dates"]; teams=sorted(" ".join(t.casefold().split()) for t in i["teams"])
    key=[i["event"]["name"],str(i.get("season","")),min(dates),teams]
    people=i.get("registry",{}).get("people",{})
    squads=i.get("players",{})
    return {"match_id":mid,"raw_sha256":sha(raw),"fixture_key":key,"dates":dates,
            "squad_sizes":[len(x) for x in squads.values()],
            "missing_player_ids":sorted({n for names in squads.values() for n in names if n not in people}),
            "source_created":d.get("meta",{}).get("created")}
def audit(latest, sources, people_path, mlflows):
    current={}; keys=collections.defaultdict(list)
    for mid,raw in records(latest):
        r=match(raw,mid)
        if r is None:raise ValueError("Non-BBL member in latest BBL archive")
        if mid in current:raise ValueError("Duplicate canonical match ID")
        current[mid]=r; keys[json.dumps(r["fixture_key"])].append(mid)
    by_id=collections.defaultdict(list); by_key=collections.defaultdict(set); by_hash=collections.defaultdict(set)
    inventories=[]
    for source in sources:
        count=0; digest=hashlib.sha256(); errors=[]
        for mid,raw in records(source):
            try:r=match(raw,mid)
            except (ValueError,KeyError,TypeError) as e:errors.append({"match_id":mid,"error":type(e).__name__});continue
            if r is None:continue
            count+=1; digest.update(mid.encode()+b"\0"+bytes.fromhex(r["raw_sha256"]))
            item={"source":str(source),"raw_sha256":r["raw_sha256"],"match_id":mid}
            by_id[mid].append(item); by_key[json.dumps(r["fixture_key"])].add(mid); by_hash[r["raw_sha256"]].add(mid)
        inventories.append({"source":str(source),"bbl_records":count,"bbl_content_digest":digest.hexdigest(),"parse_errors":errors})
    with open(people_path,encoding="utf-8-sig",newline="") as f:
        register={r["identifier"] for r in csv.DictReader(f)}
    for mid,r in current.items():
        aliases=by_key[json.dumps(r["fixture_key"])] | by_hash[r["raw_sha256"]] | {mid}
        r["historical_alias_ids"]=sorted(aliases-{mid})
        r["source_exposure"]=[e for alias in sorted(aliases) for e in by_id[alias]]
        r["disposition"]="POTENTIALLY_EXPOSED" if r["source_exposure"] else "UNRECONCILED_NOT_CONFIRMED_UNTOUCHED"
        if len(keys[json.dumps(r["fixture_key"])])>1:r["duplicate_fixture_key"]=keys[json.dumps(r["fixture_key"])]
    mlflow=[]
    for path in mlflows:
        try:
            con=sqlite3.connect("file:"+str(pathlib.Path(path).resolve())+"?mode=ro",uri=True)
            rows=con.execute("SELECT run_uuid,status,experiment_id FROM runs").fetchall()
            mlflow.append({"path":str(path),"run_count":len(rows),"runs":[{"id":r[0],"status":r[1],"experiment":r[2]} for r in rows]})
            con.close()
        except sqlite3.Error as e:mlflow.append({"path":str(path),"error":str(e)})
    return {"schema_version":"disha.bbl.exposure-inventory.v1","status":"INSUFFICIENT_EVIDENCE",
            "qualification_eligible":0,"minimum":None,"verified_shortfall":None,"sample_policy":"EVIDENCE_BASED_NO_FIXED_QUOTA","scope":"Conservative source membership, not complete match exposure proof; no independent attestation",
            "latest_archive_sha256":sha(pathlib.Path(latest).read_bytes()),"register_sha256":sha(pathlib.Path(people_path).read_bytes()),
            "register_people":len(register),"latest_matches":len(current),"potentially_exposed":sum(bool(r["source_exposure"]) for r in current.values()),
            "unreconciled":sum(not r["source_exposure"] for r in current.values()),
            "duplicate_fixture_groups":[v for v in keys.values() if len(v)>1],"sources":inventories,"mlflow":mlflow,"matches":list(current.values())}
def main():
    p=argparse.ArgumentParser();p.add_argument("--latest",required=True);p.add_argument("--prior",action="append",required=True);p.add_argument("--people",required=True);p.add_argument("--mlflow",action="append",default=[]);p.add_argument("--output",required=True);a=p.parse_args()
    report=audit(a.latest,a.prior,a.people,a.mlflow)
    with open(a.output,"x") as f:json.dump(report,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in report.items() if k not in ("matches","mlflow")},allow_nan=False))
if __name__=="__main__":main()
