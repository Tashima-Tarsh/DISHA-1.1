"""Observed innings-break roster evidence for the existing BBL matchday engine.

Historical scorecards include post-match replacement events. This adapter
reconstructs memberships, not batting-order forecasts, platform eligibility,
or pre-match substitution probabilities. Never use it to certify prospective
input availability.
"""
import re


def observed_rosters(document):
    info=document["info"]
    if (info.get("event",{}).get("name")!="Big Bash League"
            or info.get("match_type")!="T20" or info.get("gender")!="male"):
        raise ValueError("Unsupported BBL replay scope")
    squads=info.get("players",{})
    registry=info.get("registry",{}).get("people",{})
    innings=[i for i in document.get("innings",[]) if not i.get("super_over")]
    if len(squads)!=2 or len(innings)!=2 or {i.get("team") for i in innings}!=set(squads):
        raise ValueError("Require two teams and two distinct regulation innings")
    if info.get("outcome",{}).get("method") or not info.get("outcome",{}).get("winner"):
        raise ValueError("Require an unadjusted recorded winner")
    members={}
    for team,names in squads.items():
        if not isinstance(names,list) or len(names) not in (11,12):
            raise ValueError("Only 11 or 12 source participants per side supported")
        ids=[registry.get(n) for n in names]
        if any(not isinstance(p,str) or not re.fullmatch(r"[a-f0-9]{8}",p) for p in ids) or len(set(ids))!=len(ids):
            raise ValueError("Missing or duplicate canonical participant")
        members[team]=set(ids)
    if len(set.union(*members.values()))!=sum(map(len,members.values())):
        raise ValueError("Participant overlap between teams")
    changes={}
    for index,inn in enumerate(innings):
        for over in inn.get("overs",[]):
            for j,ball in enumerate(over["deliveries"]):
                replacements=ball.get("replacements",{})
                if replacements.get("role") or set(replacements)-{"match","role"}:
                    raise ValueError("Unsupported additional replacement event")
                for event in replacements.get("match",[]):
                    if event.get("reason")!="impact_player" or (index,over["over"],j)!=(1,0,0):
                        raise ValueError("Only observed innings-break impact substitutions supported")
                    team=event.get("team")
                    incoming=registry.get(event.get("in"))
                    outgoing=registry.get(event.get("out"))
                    if (team not in members or team in changes or len(members[team])!=12
                            or incoming not in members[team] or outgoing not in members[team] or incoming==outgoing):
                        raise ValueError("Invalid or ambiguous impact replacement identities")
                    changes[team]=(incoming,outgoing)
    first=innings[0]["team"]
    result={}
    for team,ids in members.items():
        if (len(ids)==12)!=(team in changes):
            raise ValueError("Twelve participants require one explicit replacement")
        if team in changes:
            incoming,outgoing=changes[team]
            before=ids-{incoming}
            after=ids-{outgoing}
            batting,fielding=(before,after) if team==first else (after,before)
            db,df=(outgoing,incoming) if team==first else (incoming,outgoing)
        else:
            batting=fielding=ids
            db=df=None
        result[team]={"batting_members":sorted(batting),"fielding_members":sorted(fielding),
                      "designated_batter":db,"designated_fielder":df}
    # Verify the membership contract against every recorded delivery. This
    # excludes unsupported temporary fielders or mid-innings roster changes.
    delivery_count=0
    for inn in innings:
        team=inn["team"]
        opponent=next(t for t in result if t!=team)
        bat=set(result[team]["batting_members"])
        field=set(result[opponent]["fielding_members"])
        for over in inn.get("overs",[]):
            for ball in over["deliveries"]:
                delivery_count+=1
                if registry.get(ball.get("batter")) not in bat or registry.get(ball.get("non_striker")) not in bat or registry.get(ball.get("bowler")) not in field:
                    raise ValueError("Recorded delivery contradicts reconstructed memberships")
                for wicket in ball.get("wickets",[]):
                    if registry.get(wicket.get("player_out")) not in bat:
                        raise ValueError("Dismissed player contradicts reconstructed membership")
                    for fielder in wicket.get("fielders",[]):
                        if fielder.get("name") and registry.get(fielder["name"]) not in field:
                            raise ValueError("Recorded fielder outside reconstructed membership")
    if not delivery_count:
        raise ValueError("No recorded deliveries")
    return {"status":"OBSERVED_REPLACEMENT_ROSTER_REPLAY_ONLY","batting_first":first,
            "teams":result,"participant_count":sum(map(len,members.values())),
            "replacement_count":len(changes),"deliveries_checked":delivery_count,
            "prematch_availability_verified":False,"batting_order_verified":False,
            "platform_roles_verified":False,"prediction_executed":False}
