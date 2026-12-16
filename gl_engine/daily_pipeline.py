"""Evidence-gated daily fixture research pipeline."""
from datetime import datetime, timezone
import hashlib
import json


def fixture_key(fixture):
    return f"{fixture.get('date')}:{fixture.get('competition')}:{fixture.get('home')}:{fixture.get('away')}:{fixture.get('venue')}"


def execute_fixture(fixture, *, models, historical_evidence, toss=None, confirmed_xi=None):
    required = ("date", "competition", "format", "home", "away", "venue")
    missing = [key for key in required if not fixture.get(key)]
    if missing:
        return {"status": "INSUFFICIENT_FIXTURE_EVIDENCE", "missing": missing}
    key = fixture_key(fixture)
    selected = models.get(fixture["format"])
    if selected is None:
        return {"status": "RESEARCH_ONLY_NO_QUALIFIED_MODEL", "fixture": key}
    if not historical_evidence.get("available"):
        return {"status": "RESEARCH_ONLY_HISTORICAL_EVIDENCE_MISSING", "fixture": key}
    if toss is None or confirmed_xi is None:
        return {"status": "PRE_MATCH_RESEARCH_READY", "fixture": key,
                "model_status": selected.get("status", "RESEARCH_ONLY"),
                "next_required_evidence": ["verified_toss", "confirmed_playing_xi"]}
    if len(confirmed_xi) != 22:
        return {"status": "XI_NOT_CONFIRMED", "fixture": key}
    return {"status": "RESEARCH_ONLY_NOT_CERTIFIED", "fixture": key,
            "model_status": selected.get("status", "RESEARCH_ONLY"),
            "simulation": "REQUIRES_QUALIFIED_JOINT_MODEL"}


def checkpoint(fixture, state):
    return {"schema_version": 1, "fixture": fixture_key(fixture), "state": state,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "checkpoint_sha256": hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()}
