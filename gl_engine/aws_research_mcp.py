"""Read-only MCP entry point for the authenticated AWS evidence API.

Run with the optional cricket-mcp dependencies. No legacy dossier fallback.
The user-supplied cutoff excludes the entire fixture date.
"""
import json
import os
import re
from datetime import date
from urllib.parse import urlencode

ROUTES={
    "career": {"id"},
    "phase": {"id","perspective"},
    "dismissals": {"id","perspective"},
    "situational": {"id","perspective"},
    "matchup-dated": {"batter","bowler"},
    "team-form": {"team"},
}
FORMATS={"T20","IT20","ODI","ODM","Test","MDM"}

def parameters(route, *, before, gender, format, competition=None, **args):
    if route not in ROUTES or set(args)!=ROUTES[route]:
        raise ValueError("Unsupported research route or arguments")
    if not isinstance(before,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",before):
        raise ValueError("Explicit ISO cutoff required")
    date.fromisoformat(before)
    if gender not in ("male","female") or format not in FORMATS:
        raise ValueError("Explicit gender and format required")
    for key,value in args.items():
        if not isinstance(value,str) or not value.strip() or len(value)>180 or any(ord(c)<32 for c in value):
            raise ValueError("Invalid argument")
        if key in ("id","batter","bowler") and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",value):
            raise ValueError("Canonical ID required")
        if key=="perspective" and value not in ("batting","bowling"):
            raise ValueError("Invalid perspective")
    out={"before":before,"gender":gender,"format":format,**args}
    if competition is not None:
        if not isinstance(competition,str) or not competition.strip() or len(competition)>180 or any(ord(c)<32 for c in competition):
            raise ValueError("Invalid competition")
        out["competition"]=competition
    return out

def fetch(route, *, before, gender, format, competition=None, **args):
    import boto3
    import requests
    from botocore.auth import SigV4Auth
    from botocore.awsrequest import AWSRequest
    p=parameters(route,before=before,gender=gender,format=format,competition=competition,**args)
    base=os.environ.get("DISHA_HISTORY_API_URL","").rstrip("/")
    match=re.fullmatch(r"https://[a-z0-9]+\.execute-api\.([a-z0-9-]+)\.amazonaws\.com/v1",base)
    if not match: raise RuntimeError("Configure DISHA_HISTORY_API_URL to the approved IAM API v1 URL")
    region=match.group(1)
    credentials=boto3.Session(region_name=region).get_credentials()
    if credentials is None:raise RuntimeError("AWS credential chain unavailable")
    url=base+"/"+route+"?"+urlencode(p)
    req=AWSRequest(method="GET",url=url)
    SigV4Auth(credentials.get_frozen_credentials(),"execute-api",region).add_auth(req)
    with requests.get(url,headers=dict(req.headers),timeout=(5,30),allow_redirects=False,stream=True) as res:
        if res.status_code!=200:raise RuntimeError("Historical API unavailable or rejected request")
        body=bytearray()
        for chunk in res.iter_content(65536):
            body.extend(chunk)
            if len(body)>2*1024*1024:raise RuntimeError("Historical response exceeds bound")
    data=json.loads(body)
    if data.get("status")!="OBSERVED_HISTORICAL_RESEARCH" or not isinstance(data.get("rows"),list):
        raise RuntimeError("Unverified API response")
    return {**data,"requested_scope":p,"observed_only":True,"live_verified":False,
            "attribution":"Cricsheet / Stephen Rushe; ODC-BY-1.0"}

def create_server():
    from mcp.server.fastmcp import FastMCP
    app=FastMCP("DISHA Cricket Evidence")
    @app.tool()
    def cricket_player_career(id:str,before:str,gender:str,format:str,competition:str|None=None)->dict:
        """Observed historical aggregates for a canonical player ID, strictly before date."""
        return fetch("career",id=id,before=before,gender=gender,format=format,competition=competition)
    @app.tool()
    def cricket_phase_stats(id:str,before:str,gender:str,format:str,perspective:str,competition:str|None=None)->dict:
        """Observed T20 fixed over bands; not official powerplay adjustments."""
        return fetch("phase",id=id,before=before,gender=gender,format=format,perspective=perspective,competition=competition)
    @app.tool()
    def cricket_head_to_head(batter:str,bowler:str,before:str,gender:str,format:str,competition:str|None=None)->dict:
        """Dated delivery aggregates using canonical batter and bowler IDs."""
        return fetch("matchup-dated",batter=batter,bowler=bowler,before=before,gender=gender,format=format,competition=competition)
    @app.tool()
    def cricket_dismissals(id:str,before:str,gender:str,format:str,perspective:str,competition:str|None=None)->dict:
        """Observed dismissal taxonomy; bowling view includes only credited wickets."""
        return fetch("dismissals",id=id,before=before,gender=gender,format=format,perspective=perspective,competition=competition)
    @app.tool()
    def cricket_situational(id:str,before:str,gender:str,format:str,perspective:str,competition:str|None=None)->dict:
        """Limited-overs first/second innings observed aggregates."""
        return fetch("situational",id=id,before=before,gender=gender,format=format,perspective=perspective,competition=competition)
    @app.tool()
    def cricket_team_form(team:str,before:str,gender:str,format:str,competition:str|None=None)->dict:
        """Historical match results for an exact team name, excluding fixture date."""
        return fetch("team-form",team=team,before=before,gender=gender,format=format,competition=competition)
    @app.tool()
    def cricket_gl_run_readiness(match_id: str, run_id: str) -> dict:
        """Read-only AWS run evidence check. Never implies predictive certification."""
        from gl_engine.gl_evidence_gate import configured_inspection
        return configured_inspection(match_id, run_id)
    return app

if __name__=="__main__":
    create_server().run(transport="stdio")
