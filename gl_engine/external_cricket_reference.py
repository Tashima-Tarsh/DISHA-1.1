"""Optional read-only reference client for asaraog/mcp-cricket.

External responses are untrusted reference text; no independent freshness or
identity verification, no private match inputs, no scoring or model promotion.
"""
import os
import re
from datetime import datetime,timezone

URL="https://cricketfornoobs.com/mcp"
ALLOWED={
    "cricket_player_career":({"name"},set()),
    "cricket_head_to_head":({"batter","bowler"},{"format"}),
    "cricket_phase_stats":({"name"},{"total_overs"}),
    "cricket_venue_stats":({"venue"},{"total_overs"}),
    "cricket_dismissals":({"player"},{"perspective"}),
    "cricket_discipline":({"player"},{"perspective","total_overs"}),
    "cricket_situational":({"player"},{"total_overs"}),
    "cricket_partnerships":({"player"},{"limit"}),
    "cricket_team_form":({"team"},{"format","gender","limit"}),
}
def validate(name,args):
    if name not in ALLOWED or not isinstance(args,dict):raise ValueError("Unsupported external reference tool")
    required,optional=ALLOWED[name]
    if not required<=set(args)<=required|optional:raise ValueError("Unexpected reference arguments")
    for k,v in args.items():
        if k=="total_overs":
            if type(v) is not int or v not in (20,50):raise ValueError("Unsupported overs")
        elif k=="limit":
            if type(v) is not int or not 1<=v<=20:raise ValueError("Limit must be 1-20")
        elif not isinstance(v,str) or not 1<=len(v)<=100 or not re.fullmatch(r"[\w .,'()\-]+",v):
            raise ValueError("Public cricket names and scope only")
    return args

async def reference(name,args):
    import asyncio
    if os.environ.get("DISHA_EXTERNAL_CRICKET_MCP")!="enabled":
        raise RuntimeError("External reference access not enabled")
    validate(name,args)
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client
    import httpx
    # Refuse redirects and bound connection/read times. Do not forward auth.
    def client_factory(headers=None,timeout=None,auth=None):
        return httpx.AsyncClient(headers=headers,timeout=httpx.Timeout(12,connect=5),follow_redirects=False,trust_env=False)
    async def call():
        async with streamablehttp_client(URL,httpx_client_factory=client_factory) as (reader,writer,_):
            async with ClientSession(reader,writer) as session:
                init=await session.initialize()
                tools=await session.list_tools()
                if name not in {t.name for t in tools.tools}:
                    raise RuntimeError("Reference tool unavailable")
                result=await session.call_tool(name,args)
                if result.isError:raise RuntimeError("Reference source reported failure")
                blocks=[c.text for c in result.content if getattr(c,"type",None)=="text"]
                if not blocks or sum(len(s) for s in blocks)>100000:
                    raise RuntimeError("Missing or oversized reference response")
                return {"status":"UNVERIFIED_EXTERNAL_REFERENCE","source":URL,"retrieved_at":datetime.now(timezone.utc).isoformat(),"server":init.serverInfo.name,"tool":name,"text":blocks,"independent_data":False,"cutoff_verified":False,"live_verified":False}
    return await asyncio.wait_for(call(),timeout=25)
