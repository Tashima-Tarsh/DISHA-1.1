"""Pure match draft validation, independent of AWS SDK."""
import datetime
import re

MATCH = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
FIELDS = {"id","date","competition","gender","format","teamA","teamB","venue","pitch","source","pool","xi","batFirst","attested","budget","maxSide","captain","vice","rulesSource","roleBounds","ownershipWeight"}

EXTRA_FIELDS = {"evidenceText","weather","pitchType","paceWickets","spinWickets","venueMatches","firstAverage","secondAverage","venueAverage","teamAForm","teamBForm"}

def validate_draft(d):
    if not isinstance(d,dict) or not FIELDS<=set(d)<=FIELDS|EXTRA_FIELDS: raise ValueError("Exact match draft fields required")
    for k in set(d)-{"xi","attested","roleBounds"}:
        if not isinstance(d[k],str) or len(d[k])>(30000 if k in ("pool","evidenceText") else 1000): raise ValueError("Invalid draft field: "+k)
    if d["id"] and not MATCH.fullmatch(d["id"]): raise ValueError("Invalid match ID")
    if d["date"]: datetime.date.fromisoformat(d["date"])
    if d["gender"] not in ("","male","female") or d["format"] not in ("","T20","IT20","ODI","T10") or d["batFirst"] not in ("","A","B"): raise ValueError("Invalid match context")
    if type(d["attested"]) is not bool: raise ValueError("Invalid confirmation")
    if not isinstance(d["xi"],list) or len(d["xi"])>22 or any(not isinstance(v,str) or not MATCH.fullmatch(v) for v in d["xi"]) or len(set(d["xi"]))!=len(d["xi"]): raise ValueError("Invalid confirmed player IDs")
    if not isinstance(d["roleBounds"],list) or len(d["roleBounds"])!=8 or any(not isinstance(v,str) or len(v)>10 for v in d["roleBounds"]): raise ValueError("Invalid role bounds")
    return d

