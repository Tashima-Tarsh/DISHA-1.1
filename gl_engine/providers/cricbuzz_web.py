"""Cricbuzz public HTML fixtures, replacing the obsolete mobile host.

Only parses JSON already delivered by the public schedule/live pages. It does
not execute JavaScript, use private endpoints, or infer an unpublished XI.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime,timezone
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin,urlparse
import requests

SOURCE="https://www.cricbuzz.com/"
LIVE=SOURCE+"cricket-match/live-scores"
SCHEDULE=SOURCE+"cricket-schedule/upcoming-series/all"
PROVIDER="cricbuzz_web"

class PublicPage(HTMLParser):
    def __init__(self):
        super().__init__();self.script=False;self.parts=[];self.flight=[];self.links=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="script":self.script=True;self.parts=[]
        if tag=="a" and a.get("href"):self.links.append(a["href"])
    def handle_data(self,data):
        if self.script:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag!="script" or not self.script:return
        self.script=False
        text="".join(self.parts)
        for match in re.finditer(r"self\.__next_f\.push\(",text):
            try:row,_=json.JSONDecoder().raw_decode(text[match.end():].lstrip())
            except ValueError:continue
            if isinstance(row,list) and len(row)>1 and row[0]==1 and isinstance(row[1],str):
                self.flight.append(row[1])

def objects(text,pattern):
    decoder=json.JSONDecoder()
    for match in re.finditer(pattern,text):
        try:row,_=decoder.raw_decode(text[match.start():])
        except ValueError:continue
        if isinstance(row,dict):yield row

def parse_records(html):
    page=PublicPage();page.feed(html)
    text="".join(page.flight)
    if not text:raise ValueError("Public Cricbuzz fixture payload missing")
    rows={}
    # Explicit group records contain the competition for the schedule-only entries.
    for group in objects(text,r'\{\s*"seriesName"\s*:'):
        if isinstance(group.get("matchInfo"),list):
            for row in group["matchInfo"]:
                if isinstance(row,dict) and row.get("matchId"):
                    rows[str(row["matchId"])]={**row,"seriesName":group["seriesName"],"_schedule":True}
    for row in objects(text,r'\{\s*"matchId"\s*:'):
        if all(k in row for k in ("team1","team2","startDate")):
            key=str(row["matchId"]);previous=rows.get(key,{})
            rows[key]={**previous,**row} if row.get("state") else {**row,**previous}
    links={}
    for href in page.links:
        url=urljoin(SOURCE,href);u=urlparse(url)
        m=re.match(r"^/live-cricket-scores/(\d+)/",u.path)
        if u.scheme=="https" and u.hostname=="www.cricbuzz.com" and m:links[m.group(1)]=url
    return rows,links

def stamp(value):
    try:
        n=int(value)
        if n<0:return None
        return datetime.fromtimestamp(n/1000,timezone.utc).isoformat()
    except (ValueError,TypeError,OverflowError,OSError):return None

def normalize(row,link=None):
    identity=str(row.get("matchId") or "")
    if not re.fullmatch(r"\d{1,12}",identity):raise ValueError("Invalid Cricbuzz match ID")
    teams=[row.get("team1") or {},row.get("team2") or {}]
    names=[t.get("teamName") for t in teams]
    ids=[str(t.get("teamId") or "") for t in teams]
    if not all(isinstance(n,str) and n.strip() for n in names) or names[0].casefold()==names[1].casefold() or not all(ids) or ids[0]==ids[1]:
        raise ValueError("Invalid Cricbuzz source teams")
    start=stamp(row.get("startDate"));end=stamp(row.get("endDate"))
    state=str(row.get("state") or "").casefold()
    status={"preview":"UPCOMING","upcoming":"UPCOMING","in progress":"LIVE","innings break":"LIVE","complete":"COMPLETED","abandon":"CANCELLED","abandoned":"CANCELLED","cancelled":"CANCELLED"}.get(state,"UNKNOWN")
    if status=="UNKNOWN" and row.get("_schedule") and start and start>datetime.now(timezone.utc).isoformat():
        status="UPCOMING"
    f=str(row.get("matchFormat") or "").upper()
    desc=str(row.get("matchDesc") or "")
    fmt="IT20" if f=="T20" and re.search(r"\bT20I\b",desc,re.I) else f if f in {"T20","ODI","TEST","T10"} else None
    series=row.get("seriesName")
    text=" ".join([str(series or ""),*names])
    gender="female" if re.search(r"\b(?:women|women's|womens)\b",text,re.I) else "male" if re.search(r"\bmen(?:'s)?\b",text,re.I) else None
    if str(series or "").casefold().startswith("big bash league"):gender="male"
    venue=row.get("venueInfo") or {}
    ground=venue.get("ground");city=venue.get("city")
    return {"id":f"{PROVIDER}:{identity}","provider":PROVIDER,"provider_id":identity,"source":SOURCE,
        "source_url":link or LIVE,"teams":names,"team_ids":ids,"start_utc":start if row.get("isTimeAnnounced") is not False else None,
        "scheduled_date":start[:10] if start else None,"end_utc":end if start and end and end>=start else None,
        "status":status,"state":row.get("state"),"stage":None,"status_text":row.get("status"),"format":fmt,
        "provider_format":row.get("matchFormat"),"gender":gender,"competition":series,
        "venue":f"{ground}, {city}" if ground and city else ground,"ground_id":venue.get("id"),
        "scope":row.get("matchType"),"scores":None,"toss":None,"playing_xi":None,"squads":None,
        "scorecard":None,"series_id":row.get("seriesId"),"series_slug":None,"match_slug":None,
        "verification":"SOURCE_REPORTED_NOT_INDEPENDENTLY_VERIFIED"}

class CricbuzzWebClient:
    provider=PROVIDER
    source=SOURCE
    def __init__(self,client=None,timeout=6):
        self.client=client or requests;self.timeout=timeout
    def page(self,url):
        r=self.client.get(url,headers={"Accept":"text/html","User-Agent":"DISHA/1.1 fixture service"},timeout=self.timeout)
        r.raise_for_status()
        if len(r.content)>3_000_000:raise ValueError("Cricbuzz public page exceeds size bound")
        return parse_records(r.text)
    def discover(self):
        combined={};errors={};invalid_events={};successful=0
        pool=ThreadPoolExecutor(max_workers=2)
        try:
            jobs={pool.submit(self.page,u):u for u in (SCHEDULE,LIVE)}
            wait(jobs,timeout=8)
            # Process schedule first; current source status supersedes future schedule metadata.
            for job,url in jobs.items():
                if not job.done():errors[url]="deadline";continue
                try:
                    rows,links=job.result();successful+=1
                    for identity,row in rows.items():
                        try:parsed=normalize(row,links.get(identity))
                        except (ValueError,TypeError,KeyError):
                            invalid_events[url]=invalid_events.get(url,0)+1
                            continue
                        old=combined.get(identity)
                        if old:
                            for k in ("competition","source_url","format","gender","start_utc","venue"):
                                if parsed.get(k) is None:parsed[k]=old.get(k)
                        combined[identity]=parsed
                except (ValueError,TypeError,KeyError,requests.RequestException) as exc:
                    errors[url]=type(exc).__name__
        finally:pool.shutdown(wait=False,cancel_futures=True)
        return list(combined.values()),{"provider":PROVIDER,"url":SOURCE,"status":"OK" if successful else "UNAVAILABLE",
              "count":len(combined),"page_errors":errors,"invalid_events":invalid_events,"observed_at":datetime.now(timezone.utc).isoformat()}
