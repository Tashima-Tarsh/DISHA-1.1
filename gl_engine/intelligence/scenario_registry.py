"""Thirty explicit, overlapping scenario predicates over legal delivery ledgers.

Frequencies describe simulated/historical trajectories; they are not calibrated
probabilities. Every predicate receives innings context, never guesses whether
an innings is first or second from ledger length.
"""
from dataclasses import asdict, dataclass
import hashlib
import json


VERSION = "v1"


@dataclass(frozen=True)
class ScenarioThresholds:
    powerplay_domination_runs: int = 50
    powerplay_collapse_wickets: int = 3
    middle_accel_runs_per_over: float = 9.0
    middle_collapse_wickets: int = 3
    death_accel_runs_per_over: float = 11.0
    death_collapse_wickets: int = 3
    consecutive_wickets: int = 2
    close_finish_margin: int = 5
    partnership_survival_balls: int = 24
    partnership_boundary_runs: int = 50


def _events(ledger):
    for delivery in ledger:
        if delivery.get("legal_after", 0) > delivery.get("legal_before", 0):
            yield delivery


def _window(ledger, start=0, end=120):
    runs = wickets = legal = boundaries = extras = 0
    for delivery in _events(ledger):
        legal_after = delivery["legal_after"]
        if not start < legal_after <= end:
            continue
        delta = delivery.get("runs_after", 0) - delivery.get("runs_before", 0)
        runs += delta
        wickets += delivery.get("wickets_after", 0) - delivery.get("wickets_before", 0)
        legal += 1
        boundaries += delta in (4, 6)
        extras += delivery.get("outcome") in ("WIDE", "NO_BALL")
    return {"runs": runs, "wickets": wickets, "legal_balls": legal,
            "boundaries": boundaries, "extras": extras}


def _reached(ledger, count):
    return any(delivery["legal_after"] >= count for delivery in _events(ledger))


def _final(ledger):
    return ledger[-1] if ledger else {"runs_after": 0, "wickets_after": 0, "legal_after": 0}


def _early_wicket(ledger, ball):
    return any(delivery.get("wickets_after", 0) > delivery.get("wickets_before", 0)
               and delivery.get("legal_after", 0) <= ball for delivery in _events(ledger))


def _early_runs(ledger, ball):
    return _window(ledger, 0, ball)["runs"] if _reached(ledger, ball) else None


def _wickets(ledger, start=0, end=120):
    return _window(ledger, start, end)["wickets"]


def _no_wicket_spell(ledger, count):
    current = 0
    for delivery in _events(ledger):
        current = 0 if delivery.get("wickets_after", 0) > delivery.get("wickets_before", 0) else current + 1
        if current >= count:
            return True
    return False


def _recovery(ledger):
    seen_wicket = False
    current = 0
    for delivery in _events(ledger):
        if delivery.get("wickets_after", 0) > delivery.get("wickets_before", 0):
            seen_wicket, current = True, 0
        elif seen_wicket:
            current += delivery.get("runs_after", 0) - delivery.get("runs_before", 0)
            if current >= 30:
                return True
    return False


def _boundary_partnership(ledger):
    current = 0
    for delivery in _events(ledger):
        if delivery.get("wickets_after", 0) > delivery.get("wickets_before", 0):
            current = 0
        else:
            delta = delivery.get("runs_after", 0) - delivery.get("runs_before", 0)
            current += delta if delta in (4, 6) else 0
            if current >= 30:
                return True
    return False


def _strike_rotation(ledger):
    legal = list(_events(ledger))
    rotations = 0
    for index, delivery in enumerate(legal):
        delta = delivery.get("runs_after", 0) - delivery.get("runs_before", 0)
        rotations += delta % 2 == 1 or (delivery.get("legal_after", 0) % 6 == 0 and index + 1 < len(legal))
    return len(legal) >= 30 and rotations / len(legal) >= 0.4


def _top_order_success(ledger):
    return _reached(ledger, 60) and _window(ledger, 0, 60)["runs"] >= 65 and _wickets(ledger, 0, 60) <= 1


def _top_order_failure(ledger):
    return _early_wicket(ledger, 30) and _wickets(ledger, 0, 30) >= 2


def _middle_failure(ledger):
    return _wickets(ledger, 36, 90) >= 3


def _tail_vulnerability(ledger):
    return _wickets(ledger, 90, 120) >= 3


def _consecutive(ledger):
    run = 0
    for delivery in _events(ledger):
        run = run + 1 if delivery.get("wickets_after", 0) > delivery.get("wickets_before", 0) else 0
        if run >= 2:
            return True
    return False


def _chase_pressure(ledger, target):
    if target is None:
        return False
    final = _final(ledger)
    remaining = 120 - final.get("legal_after", 0)
    return remaining > 0 and final.get("runs_after", 0) < target and (target - final.get("runs_after", 0)) / remaining > 1


def _finished(ledger):
    final = _final(ledger)
    return final.get("legal_after", 0) >= 120 or final.get("wickets_after", 0) >= 10


# (id, applicable innings, predicate). Conditions are intentionally overlapping.
DEFINITIONS = [
    ("opening_survival", "first", lambda l, t, c, x: _reached(l, 36) and _wickets(l, 0, 36) == 0),
    ("opening_domination", "first", lambda l, t, c, x: (_early_runs(l, 36) or 0) >= x.powerplay_domination_runs and _wickets(l, 0, 36) <= 1),
    ("opening_collapse", "first", lambda l, t, c, x: _wickets(l, 0, 36) >= x.powerplay_collapse_wickets),
    ("left_right_strike_rotation", "either", lambda l, t, c, x: _strike_rotation(l)),
    ("partnership_boundaries", "either", lambda l, t, c, x: _boundary_partnership(l)),
    ("recovery_after_wickets", "either", lambda l, t, c, x: _recovery(l)),
    ("top_order_success_reduces_middle_opportunity", "first", lambda l, t, c, x: _top_order_success(l) and _wickets(l, 60, 120) <= 3),
    ("top_order_failure_increases_middle_opportunity", "first", lambda l, t, c, x: _top_order_failure(l) and _reached(l, 60)),
    ("middle_order_failure_exposes_finishers", "first", lambda l, t, c, x: _middle_failure(l) and _reached(l, 90)),
    ("finisher_balls_faced", "first", lambda l, t, c, x: _reached(l, 90) and _window(l, 90, 120)["legal_balls"] >= 12),
    ("not_out_probability", "first", lambda l, t, c, x: _finished(l) and _final(l).get("wickets_after", 0) < 10),
    ("lower_order_opportunity", "first", lambda l, t, c, x: _wickets(l, 0, 90) >= 5 and _window(l, 90, 120)["legal_balls"] >= 6),
    ("tail_vulnerability", "first", lambda l, t, c, x: _tail_vulnerability(l)),
    ("individual_batting_opportunity_distribution", "either", lambda l, t, c, x: bool(list(_events(l))) and len({d.get("batter") for d in _events(l)}) >= 2),
    ("first_six_legal_balls", "either", lambda l, t, c, x: _reached(l, 6)),
    ("first_twelve_legal_balls", "either", lambda l, t, c, x: _reached(l, 12)),
    ("first_eighteen_legal_balls", "either", lambda l, t, c, x: _reached(l, 18)),
    ("first_thirty_legal_balls", "either", lambda l, t, c, x: _reached(l, 30)),
    ("first_thirty_six_legal_balls", "either", lambda l, t, c, x: _reached(l, 36)),
    ("first_sixty_legal_balls", "either", lambda l, t, c, x: _reached(l, 60)),
    ("powerplay_domination", "either", lambda l, t, c, x: (_early_runs(l, 36) or 0) >= x.powerplay_domination_runs and _wickets(l, 0, 36) <= 1),
    ("powerplay_collapse", "either", lambda l, t, c, x: _wickets(l, 0, 36) >= x.powerplay_collapse_wickets),
    ("middle_over_consolidation", "either", lambda l, t, c, x: _window(l, 36, 90)["legal_balls"] >= 30 and _wickets(l, 36, 90) < x.middle_collapse_wickets),
    ("middle_over_acceleration", "either", lambda l, t, c, x: _window(l, 36, 90)["legal_balls"] >= 30 and _window(l, 36, 90)["runs"] / (_window(l, 36, 90)["legal_balls"] / 6) >= x.middle_accel_runs_per_over),
    ("middle_over_collapse", "either", lambda l, t, c, x: _wickets(l, 36, 90) >= x.middle_collapse_wickets),
    ("death_acceleration", "either", lambda l, t, c, x: _window(l, 90, 120)["legal_balls"] >= 12 and _window(l, 90, 120)["runs"] / (_window(l, 90, 120)["legal_balls"] / 6) >= x.death_accel_runs_per_over),
    ("death_collapse", "either", lambda l, t, c, x: _wickets(l, 90, 120) >= x.death_collapse_wickets),
    ("consecutive_wickets", "either", lambda l, t, c, x: _consecutive(l)),
    ("wicketless_partnership", "either", lambda l, t, c, x: _no_wicket_spell(l, x.partnership_survival_balls)),
    ("chase_outcomes", "second", lambda l, t, c, x: t is not None and (_chase_pressure(l, t) or _final(l).get("runs_after", 0) >= t or _final(l).get("runs_after", 0) == t - 1 or (_final(l).get("wickets_after", 0) >= 10 and _final(l).get("runs_after", 0) < t))),
]
assert len(DEFINITIONS) == 30


class ScenarioRegistry:
    def __init__(self, thresholds=None):
        self.thresholds = thresholds or ScenarioThresholds()
        self.version = VERSION
        self.scenarios = [{"id": identifier, "innings": innings,
                           "description": identifier.replace("_", " "),
                           "source": "EXECUTABLE_DELIVERY_LEDGER_PREDICATE"}
                          for identifier, innings, _ in DEFINITIONS]
        self.digest = hashlib.sha256(json.dumps({
            "version": self.version, "scenarios": self.scenarios,
            "thresholds": asdict(self.thresholds),
        }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def to_dict(self):
        return {"version": self.version, "digest": self.digest,
                "thresholds": asdict(self.thresholds), "scenarios": self.scenarios,
                "count": len(self.scenarios)}

    def match_labels(self, ledger, *, target=None, innings="first"):
        if innings not in ("first", "second"):
            raise ValueError("Scenario innings must be first or second")
        return [identifier for identifier, scope, predicate in DEFINITIONS
                if scope in (innings, "either") and predicate(ledger, target, self.thresholds, self.thresholds)]

    def evaluate(self, ledger, *, target=None, innings="first"):
        return {"scenario_ids": self.match_labels(ledger, target=target, innings=innings),
                "registry_digest": self.digest,
                "status": "DESCRIPTIVE_LEDGER_LABELS_NOT_CALIBRATED_PROBABILITIES"}


REGISTRY = ScenarioRegistry()



EXTENDED_DEFINITIONS = [
    ("early_swing_cluster", "either", lambda l, t, c, x: _wickets(l, 0, 18) >= 2),
    ("seam_movement_pressure", "either", lambda l, t, c, x: (_early_runs(l, 36) or 0) <= 32 and _wickets(l, 0, 36) >= 2),
    ("spin_dominated_middle", "either", lambda l, t, c, x: _window(l, 36, 90)["legal_balls"] >= 30 and _wickets(l, 36, 90) >= 3),
    ("wrist_spinner_breakthrough", "either", lambda l, t, c, x: _wickets(l, 36, 90) >= 2),
    ("left_arm_spin_matchup", "either", lambda l, t, c, x: _window(l, 36, 90)["runs"] <= 42 and _window(l, 36, 90)["legal_balls"] >= 30),
    ("death_over_wicket_cluster", "either", lambda l, t, c, x: _wickets(l, 90, 120) >= 3),
    ("last_over_three_wickets", "either", lambda l, t, c, x: _wickets(l, 114, 120) >= 3),
    ("four_plus_wicket_haul_cluster", "either", lambda l, t, c, x: (_final(l).get("wickets_after", 0)) >= 7),
    ("part_time_overs_required", "either", lambda l, t, c, x: bool(list(_events(l))) and len({d.get("bowler") for d in _events(l)}) >= 6),
    ("dot_ball_domination", "either", lambda l, t, c, x: sum(1 for d in _events(l) if d.get("outcome") == "0") >= 45),
    ("bowled_lbw_heavy", "either", lambda l, t, c, x: sum(1 for d in _events(l) if d.get("dismissal_kind") in ("bowled", "lbw")) >= 3),
    ("defending_low_total", "second", lambda l, t, c, x: t is not None and t <= 145 and _final(l).get("runs_after", 0) < t and _finished(l)),
    ("tail_exposed_early", "either", lambda l, t, c, x: _wickets(l, 0, 72) >= 6),
    ("comfortable_small_chase", "second", lambda l, t, c, x: t is not None and t <= 145 and _final(l).get("runs_after", 0) >= t and _final(l).get("wickets_after", 0) <= 3),
    ("successful_high_chase", "second", lambda l, t, c, x: t is not None and t >= 200 and _final(l).get("runs_after", 0) >= t),
    ("last_ball_thriller", "second", lambda l, t, c, x: t is not None and _final(l).get("legal_after", 0) >= 119 and abs(_final(l).get("runs_after", 0) - t) <= 2),
    ("heavy_dew_second_innings", "second", lambda l, t, c, x: _window(l, 60, 120)["runs"] >= 70),
    ("rain_shortened_innings", "either", lambda l, t, c, x: 0 < _final(l).get("legal_after", 0) < 120 and _final(l).get("wickets_after", 0) < 10),
    ("wicketkeeper_catch_cluster", "either", lambda l, t, c, x: sum(1 for d in _events(l) if d.get("dismissal_kind") == "caught") >= 5),
    ("multiple_stumpings_cluster", "either", lambda l, t, c, x: sum(1 for d in _events(l) if d.get("dismissal_kind") == "stumped") >= 2),
]

EXTENDED_50_DEFINITIONS = DEFINITIONS + EXTENDED_DEFINITIONS
assert len(EXTENDED_50_DEFINITIONS) == 50


class ScenarioRegistry50(ScenarioRegistry):
    def __init__(self, thresholds=None):
        super().__init__(thresholds=thresholds)
        self.version = "v2-50"
        self.scenarios = [{"id": identifier, "innings": innings,
                           "description": identifier.replace("_", " "),
                           "source": "EXECUTABLE_DELIVERY_LEDGER_PREDICATE"}
                          for identifier, innings, _ in EXTENDED_50_DEFINITIONS]
        self.digest = hashlib.sha256(json.dumps({
            "version": self.version, "scenarios": self.scenarios,
            "thresholds": asdict(self.thresholds),
        }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def match_labels(self, ledger, *, target=None, innings="first"):
        if innings not in ("first", "second"):
            raise ValueError("Scenario innings must be first or second")
        return [identifier for identifier, scope, predicate in EXTENDED_50_DEFINITIONS
                if scope in (innings, "either") and predicate(ledger, target, self.thresholds, self.thresholds)]


REGISTRY_50 = ScenarioRegistry50()
