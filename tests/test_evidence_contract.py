import json

import pytest

from gl_engine.intelligence.evidence_contract import (
    EvidenceBundle,
    ParticipantEvidence,
    OwnershipObservation,
    evidence_bundle_from_dicts,
)


def participant(player="a0000001", **changes):
    values = {
        "match_id": "m1", "player_id": player, "team": "A", "role": "BAT",
        "credits": 9.0, "batting_position": 3, "is_starting_xi": True,
        "replacement_for": None, "source": "scorecard",
        "source_sha256": "a" * 64, "observed_at": "2025-01-01T10:00:00Z",
        "contest_lock_at": "2025-01-01T11:00:00Z",
    }
    values.update(changes)
    return ParticipantEvidence(**values)


def ownership(player="a0000001", **changes):
    values = {
        "match_id": "m1", "player_id": player,
        "source_sha256": "a" * 64, "prior_sha256": "b" * 64,
        "prior_frozen_at": "2025-01-01T09:00:00Z",
        "observed_at": "2025-01-01T10:00:00Z",
        "contest_lock_at": "2025-01-01T11:00:00Z",
        "prior_selection_pct": 40.0, "selection_pct": 42.5,
        "captain_pct": 10.0, "vice_captain_pct": 20.0,
    }
    values.update(changes)
    return OwnershipObservation(**values)


def test_participant_and_ownership_retain_provenance_and_deterministic_ids():
    person = participant(replacement_for="a0000002")
    assert person.record_id == participant(replacement_for="a0000002").record_id
    assert person.to_dict()["credits"] == 9.0
    observed = ownership()
    assert observed.captain_pct == 10.0
    assert observed.vice_captain_pct == 20.0
    assert observed.record_id == ownership().record_id
    assert observed.record_id != ownership(selection_pct=43).record_id
    json.dumps(observed.to_dict(), allow_nan=False)


def test_evidence_rejects_post_lock_naive_time_and_nonfinite_numbers():
    with pytest.raises(ValueError, match="before contest lock"):
        ownership(observed_at="2025-01-01T11:00:00Z")
    with pytest.raises(ValueError, match="[Tt]imezone"):
        ownership(observed_at="2025-01-01T10:00:00")
    with pytest.raises(ValueError, match="before observation"):
        ownership(prior_frozen_at="2025-01-01T10:00:00Z")
    with pytest.raises(ValueError, match="finite"):
        ownership(selection_pct=float("nan"))
    with pytest.raises(ValueError, match="after lock"):
        participant(observed_at="2025-01-01T12:00:00Z")


def test_bundle_enforces_unique_participants_and_one_lock_per_match():
    players = [participant(f"a{i:07d}") for i in range(1, 13)]
    bundle = EvidenceBundle(tuple(players), ())
    assert bundle.coverage["players"] == 12
    assert bundle.bundle_sha256 == EvidenceBundle(tuple(reversed(players)), ()).bundle_sha256
    with pytest.raises(ValueError, match="Duplicate"):
        EvidenceBundle((*players, players[0]), ())
    with pytest.raises(ValueError, match="lock"):
        EvidenceBundle((*players, participant("a0000013", contest_lock_at="2025-01-01T12:00:00Z")), ())


def test_bundle_rejects_ownership_for_unknown_player_and_incomplete_qualifying_match():
    players = [participant(f"a{i:07d}") for i in range(1, 13)]
    with pytest.raises(ValueError, match="participant"):
        EvidenceBundle(tuple(players), (ownership("b0000001"),))
    with pytest.raises(ValueError, match="at least 12"):
        EvidenceBundle(tuple(players[:11]), ())


def test_existing_ownership_calibrator_receives_the_same_historical_contract():
    from gl_engine.intelligence.ownership_calibration import fit_ownership_candidate

    players = [participant(f"a{i:07d}") for i in range(1, 13)]
    bundle = EvidenceBundle(tuple(players), tuple(ownership(f"a{i:07d}") for i in range(1, 13)))
    rows = bundle.ownership_rows()
    assert rows[0]["prior_selection_pct"] == 40.0
    report = fit_ownership_candidate(rows)
    assert report["status"] == "BLOCKED_INSUFFICIENT_PRELOCK_MATCHES"
    assert report["qualifying_matches"] == 1
    assert report["rejected_rows"] == 0


def test_dictionary_ingestion_is_exact_and_does_not_accept_unknown_fields():
    players = [participant(f"a{i:07d}").to_dict() for i in range(1, 13)]
    bundle = evidence_bundle_from_dicts({"participants": players, "ownership": []})
    assert len(bundle.participants) == 12
    with pytest.raises(ValueError, match="Unknown evidence"):
        evidence_bundle_from_dicts({"participants": players, "ownership": [], "guess": 1})
