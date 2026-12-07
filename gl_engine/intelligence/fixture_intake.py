"""Convert private fixture intake evidence into a workspace and sourced GL inputs.

Local identifiers are placeholders, not archive identities. Never attest a past
lineup as current XI. User-provided market values remain missing until supplied.
"""
import json
from pathlib import Path
from .workspace_schema import validate_draft

ROLES = ("WK", "BAT", "AR", "BOWL")

def workspace(snapshot, identities=None, previous_xi=()):
    if snapshot.get("schema") != "disha.fixture-intake.v1":
        raise ValueError("Unsupported fixture intake")
    identities = identities or {}
    players = snapshot["players"]
    local = {p["local_id"] for p in players}
    if len(local) != len(players) or set(identities) - local:
        raise ValueError("Duplicate or unknown local identity")
    if set(previous_xi) - local or len(set(previous_xi)) != len(previous_xi):
        raise ValueError("Invalid previous XI reference")
    if previous_xi:
        if any(sum(p["local_id"] in previous_xi and p["side"] == side for p in players) != 11 for side in ("A", "B")):
            raise ValueError("Previous XI requires eleven per side")
        if any(not identities.get(i) for i in previous_xi):
            raise ValueError("Resolve canonical archive IDs before choosing previous XI")
    rows = []
    ids = set()
    for p in players:
        pid = identities.get(p["local_id"]) or p["local_id"]
        if pid in ids or p["role"] not in ROLES or p["side"] not in ("A", "B"):
            raise ValueError("Invalid player identity, role or side")
        ids.add(pid)
        def value(k):
            return "" if p.get(k) is None else str(p[k])
        rows.append(" | ".join([pid,p["name"],p["side"],p["role"],value("credits"),value("ownership_pct"),value("captain_pct"),value("vice_pct"),",".join(map(str,p["batting_positions"])),"yes" if p["local_id"] in previous_xi else "no"]))
    v = snapshot["venue"]
    r = snapshot["rules"]
    d = dict(id=snapshot["fixture_id"],date=snapshot["date"],competition=snapshot["competition"],
        gender=snapshot["gender"],format=snapshot["format"],teamA=snapshot["teams"]["A"],teamB=snapshot["teams"]["B"],
        venue=v["name"],pitch=v["pitch"]+"; good for "+v["good_for"],source=snapshot["source"],
        pool="\n".join(rows),xi=[],batFirst="",attested=False,budget=str(r["credit_budget"]),
        maxSide=str(r["max_per_side"]),captain=str(r["captain_multiplier"]),vice=str(r["vice_multiplier"]),
        rulesSource=r["source"],roleBounds=[str(x) for role in ROLES for x in r["role_limits"][role]],ownershipWeight="",
        weather=v["weather"],pitchType=v["pitch"],paceWickets=str(v["pace_wickets"]),spinWickets=str(v["spin_wickets"]),
        venueMatches=str(v["matches"]),firstAverage=str(v["first_average"]),secondAverage=str(v["second_average"]),
        venueAverage=str(v["average"]),teamAForm=" ".join(snapshot["form"]["A"]),teamBForm=" ".join(snapshot["form"]["B"]),
        evidenceText=json.dumps({"fixture_intake":snapshot["fixture_id"],"past_status":{p["local_id"]:p["past_status"] for p in players},
            "notes":snapshot["notes"],"unresolved_archive_ids":sorted(local-set(identities))},ensure_ascii=True))
    return validate_draft(d)

def contest_inputs(snapshot):
    """No contest capacity or fee is inherited from a different fixture."""
    rules = {k:v for k,v in snapshot["rules"].items() if k != "scoring"}
    contests = []
    for c in snapshot["contests"]:
        rank = c.get("target_rank")
        if rank is None:
            continue
        fee, size, filled = c["fee"], c["capacity"], c["filled"]
        if any(type(v) is not int for v in (fee,size,filled,rank)) or fee<=0 or not 0<=filled<=size or not 1<=rank<size:
            raise ValueError("Invalid contest snapshot")
        contests.append((fee,size,filled,rank))
    if not contests or len({c[0] for c in contests}) != len(contests):
        raise ValueError("Distinct target contests required")
    return rules, tuple(contests)

def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--intake", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--identities", help="JSON mapping local IDs to verified canonical archive IDs")
    p.add_argument("--previous-xi", help="JSON list of independently verified previous XI local IDs")
    a = p.parse_args()
    snap = json.loads(Path(a.intake).read_text())
    ids = json.loads(Path(a.identities).read_text()) if a.identities else None
    xi = json.loads(Path(a.previous_xi).read_text()) if a.previous_xi else ()
    rules, contests = contest_inputs(snap)
    Path(a.output).write_text(json.dumps({"draft":workspace(snap,ids,xi),"rules":rules,"contests":contests},indent=2)+"\n")

if __name__ == "__main__":
    main()
