"""Immutable, timestamp-valid participant and pre-lock ownership evidence."""
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import math
import re

from .research_records import canonical


def _time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timezone-aware evidence required")
    return parsed.astimezone(timezone.utc)


def _digest(payload):
    return hashlib.sha256(canonical(payload)).hexdigest()


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("A valid source SHA-256 is required")


def _identity(match_id, player_id):
    if not isinstance(match_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", match_id):
        raise ValueError("Valid match ID required")
    if not isinstance(player_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", player_id):
        raise ValueError("Valid canonical player ID required")


def _pct(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if not 0 <= value <= 100:
        raise ValueError(f"{name} must be between zero and 100")
    return float(value)


def _credit(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError("Credits must be a finite nonnegative number")
    return float(value)


@dataclass(frozen=True)
class ParticipantEvidence:
    match_id: str
    player_id: str
    team: str
    role: str
    credits: float
    batting_position: int | None
    is_starting_xi: bool
    replacement_for: str | None
    source: str
    source_sha256: str
    observed_at: str
    contest_lock_at: str
    record_id: str = ""

    def __post_init__(self):
        _identity(self.match_id, self.player_id)
        _sha(self.source_sha256)
        if self.team not in ("A", "B") or self.role not in ("BAT", "BOWL", "AR", "WK"):
            raise ValueError("Valid side and platform role required")
        _credit(self.credits)
        if self.batting_position is not None and (type(self.batting_position) is not int or not 1 <= self.batting_position <= 11):
            raise ValueError("Batting position must be 1-11")
        if type(self.is_starting_xi) is not bool:
            raise ValueError("Starting-XI status must be boolean")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("Participant source required")
        if self.replacement_for is not None:
            _identity(self.match_id, self.replacement_for)
            if self.replacement_for == self.player_id:
                raise ValueError("A replacement cannot replace itself")
        if _time(self.observed_at) >= _time(self.contest_lock_at):
            raise ValueError("Participant evidence must be observed before contest lock; observed_at is after lock")
        payload = {key: value for key, value in asdict(self).items() if key != "record_id"}
        object.__setattr__(self, "record_id", _digest(payload)[:32])

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class OwnershipObservation:
    match_id: str
    player_id: str
    source_sha256: str
    prior_sha256: str
    prior_frozen_at: str
    observed_at: str
    contest_lock_at: str
    prior_selection_pct: float
    selection_pct: float
    captain_pct: float | None = None
    vice_captain_pct: float | None = None
    record_id: str = ""

    def __post_init__(self):
        _identity(self.match_id, self.player_id)
        _sha(self.source_sha256)
        _sha(self.prior_sha256)
        if not _time(self.prior_frozen_at) < _time(self.observed_at) < _time(self.contest_lock_at):
            raise ValueError("prior_frozen_at must be before observation and observation before contest lock")
        for name in ("prior_selection_pct", "selection_pct"):
            _pct(getattr(self, name), name)
        for name in ("captain_pct", "vice_captain_pct"):
            value = getattr(self, name)
            if value is not None:
                _pct(value, name)
        payload = {key: value for key, value in asdict(self).items() if key != "record_id"}
        object.__setattr__(self, "record_id", _digest(payload)[:32])

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class EvidenceBundle:
    participants: tuple[ParticipantEvidence, ...]
    ownership: tuple[OwnershipObservation, ...]
    bundle_sha256: str = ""
    coverage: dict = field(init=False)

    def __post_init__(self):
        if not self.participants:
            raise ValueError("Participant evidence is required")
        participants = {}
        for row in self.participants:
            if not isinstance(row, ParticipantEvidence):
                raise TypeError("Invalid participant record")
            key = (row.match_id, row.player_id)
            if key in participants:
                raise ValueError("Duplicate participant in match")
            participants[key] = row
        locks = {}
        for row in (*self.participants, *self.ownership):
            previous = locks.setdefault(row.match_id, _time(row.contest_lock_at))
            if previous != _time(row.contest_lock_at):
                raise ValueError("Conflicting contest lock for match")
        for row in self.ownership:
            if not isinstance(row, OwnershipObservation):
                raise TypeError("Invalid ownership record")
            if (row.match_id, row.player_id) not in participants:
                raise ValueError("Ownership must reference a match participant")
        by_match = {}
        for row in self.participants:
            by_match.setdefault(row.match_id, set()).add(row.player_id)
        too_small = [match for match, players in by_match.items() if len(players) < 12]
        if too_small:
            raise ValueError("Each ownership-eligible match requires at least 12 unique participants")
        object.__setattr__(self, "coverage", {
            "matches": len(by_match),
            "players": len(self.participants),
            "ownership_rows": len(self.ownership),
            "complete_cvc_rows": sum(row.captain_pct is not None and row.vice_captain_pct is not None
                                      for row in self.ownership),
        })
        payload = {"participants": [row.to_dict() for row in sorted(self.participants, key=lambda r: r.record_id)],
                   "ownership": [row.to_dict() for row in sorted(self.ownership, key=lambda r: r.record_id)]}
        object.__setattr__(self, "bundle_sha256", _digest(payload))

    def ownership_rows(self):
        """Adapter for the existing chronological selection% calibrator."""
        return [{
            "match_id": row.match_id, "player_id": row.player_id,
            "source_sha256": row.source_sha256, "prior_sha256": row.prior_sha256,
            "prior_frozen_at": row.prior_frozen_at, "observed_at": row.observed_at,
            "contest_lock_at": row.contest_lock_at,
            "prior_selection_pct": row.prior_selection_pct,
            "selection_pct": row.selection_pct,
        } for row in self.ownership]


def evidence_bundle_from_dicts(document):
    if not isinstance(document, dict) or set(document) != {"participants", "ownership"}:
        raise ValueError("Unknown evidence fields; participants and ownership required")
    return EvidenceBundle(
        tuple(ParticipantEvidence(**row) for row in document["participants"]),
        tuple(OwnershipObservation(**row) for row in document["ownership"]),
    )
