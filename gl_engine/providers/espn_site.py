"""Keyless public ESPN cricket scoreboards and match summaries.

Uses the public ESPN site interface, not the blocked ESPNcricinfo consumer
API. No credentials, bypasses, guessed fixtures, or administrator endpoints.
The interface is not a contracted feed; errors and unavailable data stay visible.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone
import re
import time
from urllib.parse import urlparse
import requests

HEADER = "https://site.web.api.espn.com/apis/personalized/v2/scoreboard/header"
BASE = "https://site.api.espn.com/apis/site/v2/sports/cricket"
PROVIDER = "espn_public"
SOURCE = "https://www.espn.in/cricket/"
ID = re.compile(r"^[0-9]{1,12}$")

def now():
    return datetime.now(timezone.utc).isoformat()

def sid(value):
    value=str(value or "")
    if not ID.fullmatch(value):
        raise ValueError("Invalid ESPN cricket entity ID")
    return value

def timestamp(value):
    try:
        d=datetime.fromisoformat(str(value).replace("Z","+00:00"))
        return d.astimezone(timezone.utc).isoformat() if d.tzinfo is not None else None
    except (ValueError,TypeError):
        return None

def safe_text(value):
    return value.strip() if isinstance(value,str) and value.strip() else None

def name_key(value):
    return re.sub(r"\W+","",str(value).casefold())

def status(event,competition):
    raw=competition.get("status") or event.get("fullStatus") or event.get("status") or {}
    kind=raw.get("type",{}) if isinstance(raw,dict) else {}
    state=kind.get("state") or (raw if isinstance(raw,str) else None)
    detail=" ".join(str(kind.get(k,"")) for k in ("description","detail","shortDetail"))
    if re.search(r"cancelled|canceled|abandoned|no result",detail,re.I):return "CANCELLED"
    return {"pre":"UPCOMING","in":"LIVE","post":"COMPLETED"}.get(state,"UNKNOWN")

def observed_class(comp,event,notes,league):
    card=comp.get("class") or {}
    cls=" ".join(str(card.get(k,"")) for k in ("generalClassCard","name","eventType"))
    text=" ".join([cls,str(event.get("description","")),str(league.get("name",""))]+[str(n.get("text","")) for n in notes if n.get("type") in ("matchnumber","matchdays")])
    gender="female" if re.search(r"\b(?:women|woman|women's|womens)\b",text,re.I) else None
    # These are ESPN's distinct men's international class identifiers, not fixture IDs.
    if gender is None and (str(card.get("internationalClassId")) in {"1","2","3"} or re.search(r"\bmen(?:'s)?\b",text,re.I)):
        gender="male"
    if gender is None and str(league.get("name","")).strip().casefold() in {"big bash league","indian premier league"}:
        gender="male"
    if re.search(r"\b(?:T20I|Twenty20 Internationals)\b",text,re.I):
        fmt="IT20"
    elif re.search(r"\b(?:ODI|One.Day Internationals)\b",text,re.I):
        fmt="ODI"
    elif re.search(r"\b(?:T10|10.over match)\b",text,re.I):
        fmt="T10"
    elif re.search(r"\b(?:T20|Twenty20|20.over match)\b",text,re.I):
        fmt="T20"
    elif re.search(r"\bTest\b",cls,re.I):
        fmt="TEST"
    else:
        fmt=None
    return fmt,gender

def toss_from_notes(notes,teams):
    for note in notes:
        if note.get("type")!="toss":continue
        match=re.fullmatch(r"\s*(.+?)\s*,?\s*(?:won the toss and\s+)?elected to\s+(bat|field|bowl)\s+first\s*[.!]?\s*",str(note.get("text","")),re.I)
        if not match:continue
        hits=[t for t in teams if name_key(t)==name_key(match.group(1))]
        if len(hits)==1:
            return {"winner":hits[0],"decision":"bat" if match.group(2).lower()=="bat" else "bowl"}
    return None

def source_url(event):
    for link in event.get("links") or []:
        href=safe_text(link.get("href"))
        if href:
            data=urlparse(href)
            if data.scheme=="https" and data.hostname in {"www.espn.in","www.espn.com","www.espncricinfo.com"}:
                return href
    return SOURCE

def normalize_event(event,league):
    """Normalize the observed header or scoreboard shape without inventing fields."""
    identity=sid(event.get("id"))
    series=sid(league.get("id"))
    comps=event.get("competitions") or []
    comp=comps[0] if len(comps)==1 else {}
    competitors=comp.get("competitors") or event.get("competitors") or []
    if len(competitors)!=2:raise ValueError("Exactly two source teams required")
    names=[];ids=[];scores={}
    for i,c in enumerate(competitors):
        team=c.get("team") or c
        name=safe_text(team.get("displayName") or team.get("name"))
        if not name:raise ValueError("Missing source team name")
        names.append(name);ids.append(sid(team.get("id") or c.get("id")))
        scores[str(i)]={"team":name,"team_id":ids[-1],"score":safe_text(c.get("score"))}
    if len(set(ids))!=2 or name_key(names[0])==name_key(names[1]):
        raise ValueError("Duplicate match teams")
    notes=[n for n in (event.get("notes") or [])+(comp.get("notes") or []) if isinstance(n,dict)]
    fmt,gender=observed_class(comp,event,notes,league)
    venue=comp.get("venue") or {}
    start=timestamp(comp.get("date") or event.get("date"))
    valid=comp.get("timeValid",event.get("timeValid"))
    ended=timestamp(comp.get("endDate") or event.get("endDate"))
    st=comp.get("status") or event.get("fullStatus") or {}
    return {"id":f"{PROVIDER}:{identity}","provider":PROVIDER,"provider_id":identity,
            "source":SOURCE,"source_url":source_url(event),"teams":names,"team_ids":ids,
            "start_utc":start if valid is not False else None,"scheduled_date":start[:10] if start else None,
            "end_utc":ended if start and ended and ended>=start else None,
            "status":status(event,comp),"stage":None,"state":None,
            "status_text":safe_text(st.get("summary") or st.get("longSummary")) if isinstance(st,dict) else None,
            "format":fmt,"provider_format":(comp.get("class") or {}).get("generalClassCard"),"gender":gender,
            "competition":safe_text(league.get("name")),"venue":safe_text(venue.get("fullName") or event.get("location")),
            "ground_id":venue.get("id"),"scope":"international" if (comp.get("class") or {}).get("internationalClassId") else None,
            "toss":toss_from_notes(notes,names),"scores":scores,
            "series_id":series,"series_slug":None,"match_slug":None,
            "playing_xi":None,"squads":None,"scorecard":None,
            "verification":"SOURCE_REPORTED_NOT_INDEPENDENTLY_VERIFIED"}

def player(athlete,registry=None):
    identity=sid(athlete.get("id"))
    name=safe_text(athlete.get("displayName") or athlete.get("name") or athlete.get("fullName"))
    if not name:raise ValueError("Missing source player name")
    pos=safe_text((athlete.get("position") or {}).get("name"))
    role=None
    if athlete.get("keeper") is True or (pos and re.search("wicketkeeper",pos,re.I)):role="WK"
    elif pos and re.search(r"all.?round",pos,re.I):role="AR"
    elif pos and re.search(r"\bbowler\b",pos,re.I):role="BOWL"
    elif pos and re.search(r"\bbatter\b|\bbatsman\b",pos,re.I):role="BAT"
    # ESPN site IDs are only Cricsheet cricinfo keys when the source's player-card
    # link explicitly attests that same ID in the Cricinfo namespace.
    verified=False
    for link in athlete.get("links") or []:
        u=urlparse(str(link.get("href","")))
        if u.scheme=="https" and u.hostname in ("www.cricinfo.com","www.espncricinfo.com") and u.path==f"/ci/content/player/{identity}.html":
            verified=True
    canonical=(registry or {}).get(identity) if verified else None
    return {"id":identity,"provider_id":identity,"name":name,"longName":name,
            "canonical_id":canonical,"registry_identifier":canonical,
            "roles":[pos] if pos and pos.lower()!="unknown" else [],"role":role,
            "identity_status":"EXACT_PROVIDER_ID" if canonical else "UNRESOLVED",
            "cricinfo_id_attested":verified}

def extract_rosters(summary,match,registry=None):
    teams=dict(zip(match["team_ids"],match["teams"]))
    xi={};squads={}
    for t in summary.get("squads") or []:
        name=teams.get(str((t.get("team") or {}).get("id")))
        if not name:continue
        try:squads[name]=[player(a,registry) for a in t.get("athletes") or []]
        except ValueError:continue
    for t in summary.get("rosters") or []:
        name=teams.get(str((t.get("team") or {}).get("id")))
        if not name:continue
        try:
            starters=[player(row["athlete"],registry) for row in t.get("roster") or [] if row.get("starter") is True]
        except (ValueError,KeyError,TypeError):continue
        if len(starters)==11 and len({p["id"] for p in starters})==11:
            xi[name]=starters
    if set(xi)!=set(teams.values()) or len({p["id"] for side in xi.values() for p in side})!=22:
        xi=None
    return xi,squads or None

def source_error(exc):
    """Retain provider failure class without exposing response payloads."""
    status = getattr(getattr(exc, "response", None), "status_code", None)
    if status == 404:
        return {"type":"SOURCE_SERIES_NOT_FOUND", "http_status":404, "retryable":False}
    if status in (429,500,502,503,504) or isinstance(exc,(requests.Timeout,requests.ConnectionError)):
        return {"type":"RETRYABLE_SOURCE_FAILURE", "http_status":status, "retryable":True}
    return {"type":type(exc).__name__, "http_status":status, "retryable":False}


class ESPNSiteClient:
    provider=PROVIDER
    source=SOURCE

    def __init__(self,client=None,timeout=5,registry=None):
        self.client=client or requests
        self.timeout=timeout
        self.registry=registry or {}

    def get(self,url,params=None):
        # One bounded retry for transient gateway/rate-limit failures; a permanent
        # source 404 is evidence of unavailable coverage, not a retryable outage.
        for attempt in range(2):
            response=self.client.get(url,params=params,timeout=self.timeout,
                headers={"Accept":"application/json","User-Agent":"DISHA/1.1 fixture service"})
            if response.status_code not in (429,500,502,503,504) or attempt==1:
                break
            time.sleep(0.1)
        response.raise_for_status()
        if len(response.content)>3_000_000:raise ValueError("Public scoreboard response exceeds limit")
        value=response.json()
        if not isinstance(value,dict):raise ValueError("Invalid public ESPN response")
        return value

    def board(self,league):
        today=datetime.now(timezone.utc).date()
        dates=today.strftime("%Y%m%d")+"-"+(today+timedelta(days=7)).strftime("%Y%m%d")
        return self.get(f"{BASE}/{sid(league['id'])}/scoreboard",{"dates":dates,"limit":64})

    def discover(self):
        started=now()
        try:
            header=self.get(HEADER,{"sport":"cricket"})
            leagues=[l for s in header.get("sports",[]) if s.get("slug")=="cricket" for l in s.get("leagues",[]) if isinstance(l,dict)]
            if not leagues and not header.get("sports"):raise ValueError("Public ESPN cricket catalog missing")
            output={};errors={};invalid_events={}
            for league in leagues:
                for event in league.get("events") or []:
                    try:
                        row=normalize_event(event,league);output[row["id"]]=row
                    except (ValueError,TypeError,KeyError):
                        key=str(league.get("id"))
                        invalid_events[key]=invalid_events.get(key,0)+1
            # Prioritize leagues with current Indian-team events, but preserve every
            # source event and discover all active leagues up to the bounded request budget.
            priority=sorted(leagues,key=lambda l:not any("india" in str(e.get("name","")).casefold() for e in l.get("events",[])))[:16]
            pool=ThreadPoolExecutor(max_workers=6)
            try:
                work={pool.submit(self.board,l):l for l in priority}
                wait(work,timeout=7)
                for job,l in work.items():
                    if not job.done():errors[str(l.get("id"))]="deadline";continue
                    try:
                        for e in job.result().get("events") or []:
                            try:
                                row=normalize_event(e,l)
                            except (ValueError,TypeError,KeyError):
                                key=str(l.get("id"))
                                invalid_events[key]=invalid_events.get(key,0)+1
                                continue
                            prior=output.get(row["id"],{})
                            if not row["toss"]:row["toss"]=prior.get("toss")
                            if not row["gender"]:row["gender"]=prior.get("gender")
                            if not row["format"]:row["format"]=prior.get("format")
                            output[row["id"]]=row
                    except (ValueError,KeyError,TypeError,requests.RequestException) as exc:
                        errors[str(l.get("id"))]=source_error(exc)
            finally:
                pool.shutdown(wait=False,cancel_futures=True)
            return list(output.values()),{"provider":PROVIDER,"url":SOURCE,"status":"OK","count":len(output),"observed_at":now(),"started_at":started,"series_errors":errors,"invalid_events":invalid_events}
        except (ValueError,TypeError,KeyError,requests.RequestException) as exc:
            return [],{"provider":PROVIDER,"url":SOURCE,"status":"UNAVAILABLE","count":0,"error_type":type(exc).__name__,"error":str(exc)[:300],"observed_at":now()}

    def detail(self,match,include_commentary=False):
        summary=self.get(f"{BASE}/{sid(match['series_id'])}/summary",{"event":sid(match["provider_id"])})
        header=summary.get("header") or {}
        if str(header.get("id"))!=match["provider_id"]:raise ValueError("Summary identity mismatch")
        updated=normalize_event(header,{"id":match["series_id"],"name":match["competition"]})
        if set(updated["team_ids"])!=set(match["team_ids"]):raise ValueError("Summary team mismatch")
        xi,squads=extract_rosters(summary,match,self.registry)
        notes=[n for n in summary.get("notes") or [] if isinstance(n,dict)]
        toss=toss_from_notes(notes,match["teams"]) or updated.get("toss") or match.get("toss")
        # A squad or starter list before a certain toss never becomes a confirmed XI.
        if not toss or updated["status"]=="CANCELLED":xi=None
        # Do not include unrelated proprietary news, odds, advertisements or predictions.
        cards=summary.get("matchcards") or []
        evidence={"info":{"notes":notes,"venue":(summary.get("gameInfo") or {}).get("venue")},
                  "scorecard":{"matchcards":cards} if cards else None,
                  "source_rosters":summary.get("rosters") or []}
        return {"provider":PROVIDER,"provider_id":match["provider_id"],"observed_at":now(),"source_url":match["source_url"],
                "playing_xi":xi,"squads":squads,"toss":toss,"scores":updated["scores"],"status":updated["status"],
                "format":updated["format"] or match["format"],"gender":updated["gender"] or match["gender"],
                "venue":match["venue"],"scorecard":evidence["scorecard"],"info":evidence["info"],
                "evidence":evidence,"detail_errors":{},"xi_status":"SOURCE_REPORTED_XI" if xi else "NOT_CONFIRMED"}
