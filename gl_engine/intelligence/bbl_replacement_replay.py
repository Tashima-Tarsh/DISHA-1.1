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
    candidates=[]
    for team,ids in members.items():
        if (len(ids)==12)!=(team in changes):
            raise ValueError("Twelve participants require one explicit replacement")
        if team in changes:
            incoming,outgoing=changes[team]
            # Do not infer designated roles from innings order. The replacement
            # record is validated against every delivery; only one of the two
            # batting/fielding orientations is accepted.
            candidates.append((team,incoming,outgoing))
    orientations=[]
    for mask in range(1 << len(candidates)):
        result={team:{"batting_members":sorted(ids),"fielding_members":sorted(ids),
                      "designated_batter":None,"designated_fielder":None}
                for team,ids in members.items() if team not in changes}
        for index,(team,incoming,outgoing) in enumerate(candidates):
            before=members[team]-{incoming}
            after=members[team]-{outgoing}
            batting,fielding=(before,after) if not mask & (1 << index) else (after,before)
            db,df=(outgoing,incoming) if not mask & (1 << index) else (incoming,outgoing)
            result[team]={"batting_members":sorted(batting),"fielding_members":sorted(fielding),
                          "designated_batter":db,"designated_fielder":df}
        orientations.append(result)

    # Verify each orientation against every recorded delivery. Temporary
    # fielders outside the reconstructed XI remain an explicit rejection.
    accepted=[]
    for result in orientations:
        delivery_count=0
        error=None
        for inn in innings:
            team=inn["team"]
            opponent=next(t for t in result if t!=team)
            bat=set(result[team]["batting_members"])
            field=set(result[opponent]["fielding_members"])
            for over in inn.get("overs",[]):
                for ball in over["deliveries"]:
                    delivery_count+=1
                    if registry.get(ball.get("batter")) not in bat or registry.get(ball.get("non_striker")) not in bat or registry.get(ball.get("bowler")) not in field:
                        error="Recorded delivery contradicts reconstructed memberships"
                        break
                    for wicket in ball.get("wickets",[]):
                        if registry.get(wicket.get("player_out")) not in bat:
                            error="Dismissed player contradicts reconstructed membership"
                            break
                        for fielder in wicket.get("fielders",[]):
                            if fielder.get("name") and registry.get(fielder["name"]) not in field:
                                error="Recorded fielder outside reconstructed membership"
                                break
                        if error:break
                    if error:break
                if error:break
            if error:break
        if error is None and delivery_count:
            accepted.append(result)
    if not accepted:
        raise ValueError(error or "No recorded deliveries")
    if len(accepted)!=1:
        raise ValueError("Ambiguous replacement roster orientations")
    result=accepted[0]
    delivery_count=sum(len(over["deliveries"]) for inn in innings for over in inn["overs"])
    return {"status":"OBSERVED_REPLACEMENT_ROSTER_REPLAY_ONLY","batting_first":first,
            "teams":result,"participant_count":sum(map(len,members.values())),
            "replacement_count":len(changes),"deliveries_checked":delivery_count,
            "prematch_availability_verified":False,"batting_order_verified":False,
            "platform_roles_verified":False,"prediction_executed":False}


def simulation_playing_xi(document):
    """Return retrospective fielding XIs without inferring a batting order.

    The eleven fielding members can bat and bowl in the simulator. The designated
    batter is excluded because that player cannot bowl; the designated fielder
    is included because that player can bat. This is post-match roster evidence,
    not a caller-attested pre-lock XI or confirmed batting order.
    """
    roster=observed_rosters(document)
    registry=document["info"]["registry"]["people"]
    return {team:[registry[name] for name in document["info"]["players"][team]
                  if registry[name] in set(roster["teams"][team]["fielding_members"])]
            for team in document["info"]["players"]}
