"""Immutable public fixture snapshots; caller-supplied inputs, never attested forecasts."""
from . import research_records
from .workspace_schema import validate_draft, MATCH
import math
import re

PROVIDER_FIXTURE = re.compile(r"^[A-Za-z0-9_-]+(?::[A-Za-z0-9_-]+)?$")

def save_fixture(s3, bucket, owner, request):
    if not isinstance(request, dict) or set(request) != {"draft", "research_only"} or request["research_only"] is not True:
        raise ValueError("Exact fixture draft and research_only=true required")
    draft = request["draft"]
    if not isinstance(draft, dict):
        raise ValueError("Fixture draft must be an object")
    match_id = draft.get("id")
    if not isinstance(match_id, str) or len(match_id) > 100 or not PROVIDER_FIXTURE.fullmatch(match_id):
        raise ValueError("A canonical fixture ID is required")
    # The existing private workspace validation accepts unprefixed IDs. Validate
    # the same schema without changing that boundary or the stored provider ID.
    validate_draft({**draft, "id": match_id.replace(":", "-")})
    if any(not draft[k].strip() for k in ("date", "competition", "gender", "format", "teamA", "teamB", "venue", "source", "pool")) or draft["teamA"] == draft["teamB"]:
        raise ValueError("Match identity, teams, venue, sourced player pool and date required")
    if draft["attested"]:
        raise ValueError("Shared fixture snapshots cannot carry confirmation")
    player_ids=set()
    players=0
    for line in draft["pool"].splitlines():
        if not line.strip():
            continue
        cells=[v.strip() for v in line.split("|")]
        if len(cells) not in (6,10) or not cells[1] or cells[2] not in ("A","B") or cells[3] not in ("WK","BAT","AR","BOWL"):
            raise ValueError("Invalid saved player pool row")
        players+=1
        if cells[0]:
            if not MATCH.fullmatch(cells[0]) or cells[0] in player_ids:
                raise ValueError("Invalid or duplicate canonical player ID")
            player_ids.add(cells[0])
        for val, low, high in [(cells[4],0,50),(cells[5],0,100)]+([(cells[6],0,100),(cells[7],0,100)] if len(cells)==10 else []):
            if val:
                n=float(val)
                if not math.isfinite(n) or not low <= n <= high or (high==50 and n==0):
                    raise ValueError("Invalid saved credits or selection percentage")
    if not 1 <= players <= 100 or not set(draft["xi"]) <= player_ids:
        raise ValueError("Invalid saved roster or XI IDs")
    report = {"schema_version": 1, "status": "CALLER_SUPPLIED_FIXTURE_SNAPSHOT", "research_only": True,
              "live_xi_verified": False, "contest_rank_calibrated": False, "draft": draft}
    return research_records.save(s3, bucket, owner, "fixture", match_id, request, report)
