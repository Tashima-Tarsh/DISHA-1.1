"""Versioned point-in-time state for one delivery; no implicit future evidence."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import math
import re

from .delivery import format_phase


_FORMATS = {
    "T20": (20, 6, 2), "IT20": (20, 6, 2), "ODI": (50, 6, 2),
    "T10": (10, 6, 2), "HUNDRED": (20, 5, 2), "TEST": (90, 6, 4),
}
_MISSING = object()


def _time(value, name="observed_at"):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError(f"{name} must be timezone-aware")
    return parsed.astimezone(timezone.utc)


def _int(value, name, low, high=None):
    if type(value) is not int or value < low or (high is not None and value > high):
        raise ValueError(f"Invalid {name}")
    return value


def _number(value, name, low=0.0):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    if value < low:
        raise ValueError(f"{name} must be nonnegative")
    return float(value)


def _evidence(value, name, observed_at):
    if value is None:
        return None
    if not isinstance(value, dict) or not isinstance(value.get("source"), str) or not value["source"].strip():
        raise ValueError(f"{name} requires a source")
    if _time(value["observed_at"], name) > observed_at:
        raise ValueError(f"{name} is timestamped after delivery state")
    return dict(value)


@dataclass(frozen=True)
class DeliveryState:
    format: str
    competition: str
    venue: str
    innings: int
    over: int
    ball: int
    striker: str
    non_striker: str
    bowler: str
    batting_hand: str | None
    bowling_style: str | None
    runs: int
    wickets: int
    balls_remaining: int
    required_run_rate: float | None
    batter_balls_faced: int
    bowler_workload: int
    partnership_runs: int
    match_phase: str
    weather: dict | None
    pitch_evidence: dict | None
    pre_match_history: dict = field(default_factory=dict)
    observed_at: str = "2026-12-23T00:00:00Z"

    def __post_init__(self):
        fmt = self.format.upper()
        if fmt not in _FORMATS:
            raise ValueError("Unsupported format")
        object.__setattr__(self, "format", "T20" if fmt == "IT20" else fmt)
        overs, balls_per_over, max_innings = _FORMATS[fmt]
        if not all(isinstance(value, str) and value.strip() for value in (self.competition, self.venue)):
            raise ValueError("Competition and venue are required")
        _int(self.innings, "innings", 1, max_innings)
        _int(self.over, "over", 0, overs - 1)
        _int(self.ball, "ball", 1, balls_per_over)
        if len({self.striker, self.non_striker, self.bowler}) != 3:
            raise ValueError("Striker, non-striker and bowler must be distinct")
        if any(not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", value)
               for value in (self.striker, self.non_striker, self.bowler)):
            raise ValueError("Valid participant IDs required")
        _int(self.runs, "runs", 0)
        _int(self.wickets, "wickets", 0, 9)
        _int(self.balls_remaining, "balls_remaining", 0, overs * balls_per_over)
        if self.balls_remaining > overs * balls_per_over - (self.over * balls_per_over + self.ball - 1):
            raise ValueError("balls_remaining exceeds remaining match allocation")
        if self.required_run_rate is not None:
            _number(self.required_run_rate, "required_run_rate")
        elif self.innings == 2 and self.balls_remaining:
            raise ValueError("A chase requires required_run_rate")
        _int(self.batter_balls_faced, "batter_balls_faced", 0)
        cap = 90 * 6 if self.format == "TEST" else (overs // 5) * balls_per_over
        if self.bowler_workload > cap:
            raise ValueError("Invalid bowler workload")
        _int(self.bowler_workload, "bowler_workload", 0, cap)
        _int(self.partnership_runs, "partnership_runs", 0)
        if self.partnership_runs > self.runs:
            raise ValueError("partnership runs cannot exceed innings runs")
        phase = ("POWERPLAY" if self.over < (4 if self.format == "HUNDRED" else 80)
                 else "DEATH" if self.format == "HUNDRED" and self.over >= 16 else "MIDDLE") if self.format in ("HUNDRED", "TEST") else format_phase(self.over, self.format)
        if self.match_phase != phase:
            raise ValueError("Invalid match phase for over and format")
        observed_at = _time(self.observed_at)
        object.__setattr__(self, "weather", _evidence(self.weather, "weather", observed_at))
        object.__setattr__(self, "pitch_evidence", _evidence(self.pitch_evidence, "pitch_evidence", observed_at))
        if not isinstance(self.pre_match_history, dict):
            raise ValueError("pre_match_history must be an immutable historical mapping")
        json.dumps(self.pre_match_history, allow_nan=False)

    @property
    def balls_per_over(self):
        return _FORMATS[self.format][1]

    def to_dict(self):
        from dataclasses import asdict
        payload = asdict(self)
        payload["missing_fields"] = sorted(name for name in ("weather", "pitch_evidence", "batting_hand", "bowling_style")
                                            if getattr(self, name) is None)
        return payload

    def fingerprint(self):
        raw = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        return hashlib.sha256(raw).hexdigest()
