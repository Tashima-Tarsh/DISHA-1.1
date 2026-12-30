"""
ball_simulator.py
Nine-event simplified research match simulator.

Models delivery outcomes over 9 discrete events:
O = {0, 1, 2, 3, 4, 6, WICKET, WIDE, NO_BALL}
Supports injectable conditional delivery probabilities and versioned score calculation.
The event taxonomy and default priors are simplified and uncalibrated.
"""

from typing import Dict, Any, List, Optional
import numpy as np
from .official_scoring import score_official, RULE_VERSION

# Single event vocabulary for training and simulation.
from .intelligence.delivery import DeliveryModel, OUTCOMES, FORMAT_OVERS, format_phase
from .intelligence.lightgbm_adapter import LightGBMDeliveryAdapter
from .intelligence.match_feature_state import delivery_snapshot
from .intelligence.event_model import DISMISSALS, ShrunkDismissalModel
from .intelligence.fielding import FieldingRequest, attribute_fielding
from .intelligence.models import m20, m21

# Compatibility exports for downstream consumers. Derive from the same dated
# scorer used at runtime instead of maintaining a second independent table.
def _rule_points(**stats):
    return score_official(match_format="T20", is_playing=False, **stats)["total_points"]

PTS_RUN = _rule_points(runs=1, balls_faced=1)
PTS_FOUR = _rule_points(runs=4, fours=1, balls_faced=1) - 4 * PTS_RUN
PTS_SIX = _rule_points(runs=6, sixes=1, balls_faced=1) - 6 * PTS_RUN
PTS_WICKET = _rule_points(wickets=1)
PTS_DOT_BALL = _rule_points(dots=1, overs_bowled=0.1)
PTS_LBW_BOWLED = _rule_points(wickets=1, bowled_lbw=1) - PTS_WICKET
PTS_MAIDEN = _rule_points(maidens=1, overs_bowled=1)
PTS_DUCK = _rule_points(balls_faced=1, was_dismissed=True)
PTS_STARTING_XI = score_official(match_format="T20")["total_points"]

def resolve_phase_cohort(gender: Optional[str], match_format: Optional[str], competition: Optional[str] = None) -> Optional[str]:
    """Map fixture metadata to its Cricsheet-fitted universal phase-prior cohort (17 cohorts)."""
    fmt = (match_format or "").strip().upper()
    comp = (competition or "").strip().lower()
    g = (gender or "").strip().lower()
    is_female = g in ("female", "women", "woman")
    if "hundred" in comp:
        return "THE_HUNDRED_W" if is_female else "THE_HUNDRED_M"
    if fmt in ("ODI", "ODM"):
        return "FEMALE_ODI" if is_female else "MALE_ODI"
    if fmt not in ("T20", "IT20"):
        return None
    if "women's big bash" in comp or comp == "wbbl":
        return "WBBL"
    if "big bash" in comp or comp == "bbl":
        return "WBBL" if is_female else "BBL"
    if "women's premier" in comp or comp == "wpl":
        return "WPL"
    if "indian premier" in comp or comp == "ipl":
        return "IPL"
    if "sa20" in comp:
        return "SA20"
    if "ilt20" in comp or "international league t20" in comp:
        return "ILT20"
    if "caribbean premier" in comp or comp == "cpl":
        return "CPL"
    if "pakistan super" in comp or comp == "psl":
        return "PSL"
    if "major league cricket" in comp or comp == "mlc":
        return "MLC"
    if "blast" in comp:
        return "T20_BLAST"
    if is_female:
        return "FEMALE_T20_FM"
    if fmt == "IT20" or "international" in comp or "t20i" in comp:
        return "MALE_T20I_FM"
    return None


class BallByBallGenerativeSimulator:
    _CALIBRATED_CACHE: Optional[Dict[str, Any]] = None

    @classmethod
    def _load_calibrated_priors(cls) -> Dict[str, Any]:
        if cls._CALIBRATED_CACHE is None:
            import json
            from pathlib import Path
            data_path = Path(__file__).with_name("data") / "calibrated_phase_priors.json"
            cls._CALIBRATED_CACHE = json.loads(data_path.read_text(encoding="utf-8"))["cohorts"]
        return cls._CALIBRATED_CACHE

    def __init__(self, seed: int = 42, delivery_model=None, match_format='T20', venue=None, spell_policy=None, dismissal_model=None, fielding_model=None, wicketkeeper=None, phase_rates=None, cohort: Optional[str] = None, apply_dispersion: bool = True):
        self.spell_policy=spell_policy
        self.phase_rates = phase_rates
        self.dismissal_model = dismissal_model
        self.fielding_model = fielding_model
        self.wicketkeeper = wicketkeeper
        self.venue=venue
        if match_format not in FORMAT_OVERS:raise ValueError('Unknown simulation format')
        if match_format!='T20' and delivery_model is None:raise ValueError('Trained format-specific model required')
        self.match_format=match_format
        self.overs_limit=FORMAT_OVERS[match_format]
        self.bowler_cap=self.overs_limit//5
        self.rng = np.random.default_rng(seed)
        self.delivery_model = delivery_model
        self.cohort = cohort
        self.apply_dispersion = apply_dispersion
        if cohort is not None and cohort not in self._load_calibrated_priors():
            raise ValueError(f"Unknown phase calibration cohort: {cohort}")
        self._probability_cache = {}

    def _calibrated_phase_probs(self, phase: str, pitch_class: str) -> np.ndarray:
        key = (phase, pitch_class)
        cached = self._probability_cache.get(key)
        if cached is not None:
            return cached
        base = self._get_phase_base_probs(phase, pitch_class)
        if self.phase_rates is None or self.delivery_model is not None:
            self._probability_cache[key] = base
            return base
        rate = self.phase_rates.get(phase)
        if not rate:
            self._probability_cache[key] = base
            return base
        target = float(rate.get("runs_per_delivery", 0))
        if target <= 0:
            raise ValueError("Phase runs per delivery must be positive")
        expected = sum(runs * float(base[index]) for index, runs in enumerate((0, 1, 2, 3, 4, 6)))
        if expected <= 0:
            raise ValueError("Invalid baseline scoring rate")
        # Preserve the normalized event shape while calibrating scoring rate.
        weights = base.copy()
        run_classes = [0, 1, 2, 3, 4, 5]
        weights[run_classes] *= target / expected
        probabilities = weights / weights.sum()
        self._probability_cache[key] = probabilities
        return probabilities

    def _get_phase_base_probs(self, phase: str, pitch_class: str) -> np.ndarray:
        """Returns baseline delivery probability distribution across 9 outcomes."""
        # Outcomes: [0, 1, 2, 3, 4, 6, WICKET, WIDE, NO_BALL]
        if self.cohort is not None:
            phase_key = phase if phase in ("POWERPLAY", "MIDDLE", "DEATH") else "DEATH"
            base = np.array(self._load_calibrated_priors()[self.cohort]["phases"][phase_key]["probs"], dtype=float)
        elif phase == "POWERPLAY": # overs 1-6 (legacy uncalibrated default)
            base = np.array([0.48, 0.24, 0.05, 0.01, 0.12, 0.04, 0.035, 0.020, 0.005])
        elif phase == "MIDDLE":  # overs 7-15 (legacy uncalibrated default)
            base = np.array([0.36, 0.42, 0.07, 0.01, 0.07, 0.03, 0.025, 0.012, 0.003])
        else: # DEATH overs 16-20 (legacy uncalibrated default)
            base = np.array([0.28, 0.34, 0.08, 0.02, 0.12, 0.08, 0.060, 0.018, 0.002])

        if pitch_class == "FLAT_HIGHWAY":
            base[4] *= 1.25 # more 4s
            base[5] *= 1.30 # more 6s
            base[0] *= 0.85 # fewer dots
        elif pitch_class == "DRY_TURNER":
            base[6] *= 1.35 # more wickets
            base[0] *= 1.20 # more dots
            base[5] *= 0.65 # fewer 6s

        return base / np.sum(base)

    def simulate_innings(
        self,
        batting_lineup: List[Dict[str, Any]],
        bowling_attack: List[Dict[str, Any]],
        target: Optional[int] = None,
        pitch_class: str = "BALANCED",
        bowling_schedule=None, trace=None, feature_states=None, fielding_xi=None, wicketkeeper_override=None,
        max_overs=None, max_wickets=10
    ) -> Dict[str, Dict[str, Any]]:
        """Simulate a simplified T20 innings with separate legal and physical balls.

        WICKET represents a bowler-credited dismissal; extras represent only
        their penalty run. This is a rules-tested research simulator, not a
        fitted player-specific forecast or complete cricket event taxonomy.
        """
        effective_overs = self.overs_limit if max_overs is None else max_overs
        if type(effective_overs) is not int or not 1 <= effective_overs <= self.overs_limit:
            raise ValueError("max_overs must be an integer in [1, format overs] (reduced-overs match)")
        if type(max_wickets) is not int or not 1 <= max_wickets <= 10:
            raise ValueError("max_wickets must be an integer in [1, 10]")
        local_cap = max(1, effective_overs // 5)
        bat_ids = [p["id"] for p in batting_lineup]
        bowl_ids = [p["id"] for p in bowling_attack]
        fielding_roles = {p["id"]: p.get("role") for p in bowling_attack}
        wicketkeeper = wicketkeeper_override or (self.wicketkeeper(tuple(bowl_ids), fielding_roles) if callable(self.wicketkeeper) else (self.wicketkeeper or next((pid for pid, role in fielding_roles.items() if role == "WK"), None)))
        if fielding_xi is not None and (len(fielding_xi) != 11 or len(set(fielding_xi)) != 11 or set(bat_ids) & set(fielding_xi)):
            raise ValueError("Fielding XI must contain 11 distinct opposition players")
        if wicketkeeper is not None and wicketkeeper not in (fielding_xi or bowl_ids):
            raise ValueError("Wicketkeeper must belong to fielding XI")
        if len(bat_ids) != 11 or len(set(bat_ids)) != 11:
            raise ValueError("Exactly 11 unique batters required")
        if not 5 <= len(bowl_ids) <= 11 or len(set(bowl_ids)) != len(bowl_ids) or set(bat_ids) & set(bowl_ids):
            raise ValueError("Require 5-11 unique opposition bowlers")
        if target is not None and (type(target) is not int or target < 1):
            raise ValueError("Target must be a positive integer")
        if trace is not None:
            trace.setdefault("bowling_overs", [])
            trace.setdefault("dismissals", [])
        if bowling_schedule is not None:
            if (len(bowling_schedule)!=effective_overs or not set(bowling_schedule)<=set(bowl_ids)
                    or any(bowling_schedule.count(pid)>local_cap for pid in bowl_ids)
                    or any(a==b for a,b in zip(bowling_schedule,bowling_schedule[1:]))):
                raise ValueError("Invalid planned bowling schedule")
        if isinstance(self.delivery_model, LightGBMDeliveryAdapter):
            if feature_states is None:
                raise ValueError("Corrected candidate requires per-player pre-match feature states")
            for pid in bat_ids + bowl_ids:
                if pid not in feature_states:
                    raise ValueError(f"Missing pre-match feature state: {pid}")
        elif feature_states is not None:
            raise ValueError("Feature states are supported only by the corrected model adapter")
        player_stats = {
            pid: {"runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False,
                  "wickets": 0, "bowled_lbw": 0, "overs": 0, "legal_balls": 0, "conceded": 0, "dots": 0, "maidens": 0,
                  "catches": 0, "stumpings": 0, "run_outs_direct": 0, "run_outs_indirect": 0}
            for pid in list(dict.fromkeys(bat_ids + bowl_ids + list(fielding_xi or [])))}
        total_runs = total_wkts = legal = physical = 0
        bowler_dismissals = 0

        striker, non_striker, next_batter = 0, 1, 2
        last_bowler = None
        current_bowler = None
        free_hit = False
        over_conceded = 0
        used_overs={};last_over={}
        _disp_b = 1.0
        _disp_w = 1.0
        if self.cohort is not None and self.apply_dispersion and self.delivery_model is None:
            _disp_cfg = self._load_calibrated_priors()[self.cohort].get("dispersion")
            if _disp_cfg and hasattr(self.rng, "normal"):
                _sb = float(_disp_cfg.get("sigma_boundary", 0.0))
                _sw = float(_disp_cfg.get("sigma_wicket", 0.0))
                _rho = float(_disp_cfg.get("corr_b_w", -0.35))
                _zb = float(self.rng.normal(0.0, _sb)) if _sb > 0 else 0.0
                _zw = (float(self.rng.normal(0.0, _sw)) + _rho * (_zb / max(_sb, 1e-6)) * _sw) if _sw > 0 else 0.0
                _disp_b = float(np.exp(np.clip(_zb, -0.85, 0.85)))
                _disp_w = float(np.exp(np.clip(_zw, -0.85, 0.85)))
        while legal < effective_overs*6 and total_wkts < max_wickets and (target is None or total_runs < target):
            physical += 1
            if physical > 2000:
                raise RuntimeError("Delivery simulation did not terminate")
            over = legal // 6
            if current_bowler is None:
                eligible = [pid for pid in bowl_ids
                            if pid != last_bowler and player_stats[pid]["legal_balls"] < local_cap*6]
                if not eligible:
                    raise RuntimeError("No legal bowler available")
                # Least-used first keeps the remaining over schedule feasible.
                if bowling_schedule is None and self.spell_policy is not None:
                    current_bowler=self.spell_policy.choose(bowl_ids,used_overs,last_bowler,over,total_wkts,last_over,self.rng)
                else:
                    current_bowler = (min(eligible, key=lambda pid: player_stats[pid]["legal_balls"])
                                      if bowling_schedule is None else bowling_schedule[over])
                used_overs[current_bowler]=used_overs.get(current_bowler,0)+1
                last_over[current_bowler]=over
                if trace is not None:trace['bowling_overs'].append([over,current_bowler,bat_ids[striker],total_wkts])
                if current_bowler not in eligible:
                    raise RuntimeError("Planned bowler not legally available")
            delivery_bowler = current_bowler
            delivery_batter = bat_ids[striker]
            bowl = player_stats[current_bowler]
            bat = player_stats[bat_ids[striker]]
            phase = format_phase(over,self.match_format)
            raw_probs = (self._calibrated_phase_probs(phase, pitch_class)
                         if self.delivery_model is None else
                         self.delivery_model.predict(delivery_snapshot(feature_states, delivery_batter, delivery_bowler, phase), free_hit=free_hit)
                         if isinstance(self.delivery_model, LightGBMDeliveryAdapter) else self.delivery_model(
                             batter_id=bat_ids[striker], bowler_id=current_bowler,
                             phase=phase, pitch_class=pitch_class, legal_balls=legal,
                             runs=total_runs, wickets=total_wkts, target=target,
                             free_hit=free_hit,venue=self.venue,innings=1 if target is None else 2,
                             **({"batter_hand": batting_lineup[striker].get("batting_hand"),
                                 "bowler_hand": next((q.get("bowling_hand") for q in bowling_attack if q["id"]==current_bowler), None),
                                 "bowler_style": next((q.get("bowling_style") for q in bowling_attack if q["id"]==current_bowler), None)}
                                if any(k in batting_lineup[striker] for k in ("batting_hand",)) or any(k in q for q in bowling_attack for k in ("bowling_hand","bowling_style")) else {})))
            probs = np.asarray(raw_probs, dtype=float).copy()
            if self.delivery_model is None and (_disp_b != 1.0 or _disp_w != 1.0):
                probs[4] *= _disp_b
                probs[5] *= _disp_b
                probs[2] *= (0.5 + 0.5 * _disp_b)
                probs[0] /= max(0.4, 0.4 + 0.6 * _disp_b)
                probs[6] *= _disp_w
            if probs.shape != (len(OUTCOMES),) or not np.isfinite(probs).all() or (probs < 0).any():
                raise ValueError("Invalid delivery probabilities")
            if free_hit and not hasattr(self.delivery_model, "dismissal_probabilities"):
                probs[OUTCOMES.index("WICKET")] = 0
            if free_hit and hasattr(self.delivery_model, "dismissal_probabilities"):
                joint = self.delivery_model.dismissal_probabilities(
                    delivery_snapshot(feature_states, delivery_batter, delivery_bowler, phase) if feature_states is not None else {}, free_hit=True)
                wicket_mass = sum(joint.values())
                if wicket_mass <= 0:
                    probs[OUTCOMES.index("WICKET")] = 0
                else:
                    probs[OUTCOMES.index("WICKET")] = wicket_mass
            if probs.sum() <= 0:
                raise ValueError("No admissible delivery probability")
            outcome = self.rng.choice(OUTCOMES, p=probs / probs.sum())
            dismissal_free_hit = free_hit
            # MCC 16.6: running stops at the win. Boundaries score in full.
            if target is not None and outcome in ("2", "3"):
                outcome = str(min(int(outcome), target - total_runs))
            event = None
            if trace is not None and "deliveries" in trace:
                event = {"physical": physical, "legal_before": legal,
                         "runs_before": total_runs, "wickets_before": total_wkts,
                         "free_hit_before": free_hit, "batter": bat_ids[striker],
                         "non_striker": bat_ids[non_striker], "bowler": current_bowler,
                         "outcome": str(outcome)}
                trace["deliveries"].append(event)
            if outcome in ("WIDE", "NO_BALL"):
                total_runs += 1
                bowl["conceded"] += 1
                over_conceded += 1
                free_hit = free_hit or outcome == "NO_BALL"
                if event is not None:
                    event.update(legal_after=legal, runs_after=total_runs, wickets_after=total_wkts)
                continue
            free_hit = False
            legal += 1
            bat["balls"] += 1
            bowl["legal_balls"] += 1
            count = bowl["legal_balls"]
            bowl["overs"] = count // 6 + (count % 6) / 10
            if outcome == "WICKET":
                total_wkts += 1
                dismissal_kind = None
                if dismissal_free_hit:
                    dismissal_kind = "run out"
                elif self.dismissal_model is not None:
                    probabilities = self.dismissal_model.conditional_probabilities(phase, self.venue)
                    values = np.asarray([probabilities[k] for k in DISMISSALS], dtype=float)
                    values /= values.sum()
                    dismissal_kind = DISMISSALS[self.rng.choice(len(DISMISSALS), p=values)]
                if trace is not None:trace['dismissals'].append([over,legal,bat_ids[striker],current_bowler,total_runs] + ([dismissal_kind] if dismissal_kind else []))
                if event is not None:
                    event["dismissal_kind"] = dismissal_kind
                bat["out"] = True
                if dismissal_kind != "run out":
                    bowl["wickets"] += 1
                    bowler_dismissals += 1
                if dismissal_kind in ("bowled", "lbw"):
                    bowl["bowled_lbw"] += 1
                bowl["dots"] += 1
                attribution = None
                if dismissal_kind == "caught and bowled":
                    player_stats[current_bowler]["catches"] += 1
                    attribution = current_bowler
                elif dismissal_kind in ("caught", "stumped", "run out") and self.fielding_model:
                    request = FieldingRequest(dismissal_kind, bat_ids[striker], current_bowler,
                                               tuple(bowl_ids), wicketkeeper, phase,
                                               None if fielding_xi is None else tuple(fielding_xi))
                    attribution = attribute_fielding(request, self.fielding_model)
                    if dismissal_kind in ("caught", "caught and bowled") and attribution is not None:
                        player_stats[attribution]["catches"] += 1
                    elif dismissal_kind == "stumped" and attribution is not None:
                        player_stats[attribution]["stumpings"] += 1
                    elif dismissal_kind == "run out" and attribution is not None:
                        for fielder, directness in attribution.items():
                            player_stats[fielder]["run_outs_" + directness] += 1
                if event is not None and attribution is not None:
                    event["fielding_attribution"] = attribution
                if total_wkts < 10:
                    striker = next_batter
                    next_batter += 1
            else:
                runs = int(outcome)
                total_runs += runs
                bat["runs"] += runs
                bowl["conceded"] += runs
                over_conceded += runs
                if runs == 0:
                    bowl["dots"] += 1
                elif runs == 4:
                    bat["fours"] += 1
                elif runs == 6:
                    bat["sixes"] += 1
                if runs % 2:
                    striker, non_striker = non_striker, striker
            if legal % 6 == 0:
                if over_conceded == 0:
                    bowl["maidens"] += 1
                over_conceded = 0
                striker, non_striker = non_striker, striker
                last_bowler, current_bowler = current_bowler, None
            if event is not None:
                event.update(legal_after=legal, runs_after=total_runs, wickets_after=total_wkts)
        if (sum(player_stats[p]["legal_balls"] for p in bowl_ids) != legal
                or sum(player_stats[p]["balls"] for p in bat_ids) != legal
                or sum(player_stats[p]["conceded"] for p in bowl_ids) != total_runs
                or sum(player_stats[p]["wickets"] for p in bowl_ids) != bowler_dismissals
                or sum(player_stats[p]["out"] for p in bat_ids) != total_wkts
                or any(player_stats[p]["legal_balls"] > local_cap * 6 for p in bowl_ids)):
            raise RuntimeError("Innings accounting failed")
        if trace is not None and "deliveries" in trace:
            from .intelligence.match_ledger import audit_innings, verify_scorecard
            replay = audit_innings(trace["deliveries"], bat_ids, bowl_ids,
                                   match_format=self.match_format, target=target,
                                    fielding_ids=fielding_xi, wicketkeeper=wicketkeeper, max_overs=effective_overs)
            trace["ledger_verified"] = verify_scorecard(replay, player_stats)
        if trace is not None:trace.update({'runs':total_runs,'wickets':total_wkts,'legal_balls':legal,'batting_order':bat_ids,'target':target})
        return player_stats

    def play_super_over(self, team_a_first_batting, team_b_first_bowling, team_b_batting, team_a_bowling, pitch_class="BALANCED"):
        """Full tie-break: A bats first (1 over, max 2 wkts), B chases first_total+1."""
        t1 = {"bowling_overs": [], "dismissals": []}
        self.simulate_innings(team_a_first_batting, team_b_first_bowling, pitch_class=pitch_class, trace=t1, max_overs=1, max_wickets=2)
        t2 = {"bowling_overs": [], "dismissals": []}
        target = t1["runs"] + 1
        self.simulate_innings(team_b_batting, team_a_bowling, target=target, pitch_class=pitch_class, trace=t2, max_overs=1, max_wickets=2)
        winner = "B" if t2["runs"] >= target else "A" if t2["runs"] < t1["runs"] else "DRAW"
        return {"winner": winner, "first": {"runs": t1["runs"], "wickets": t1["wickets"]},
                "second": {"runs": t2["runs"], "wickets": t2["wickets"]}, "traces": [t1, t2]}

    def compute_fantasy_points(self, stats: Dict[str, Any], is_xi: bool = True) -> float:
        """Use the existing dated scoring service for represented statistics only."""
        legal = stats.get("legal_balls")
        overs = stats["overs"] if legal is None else legal // 6 + (legal % 6) / 10
        return score_official(
            match_format=self.match_format, runs=stats["runs"], fours=stats["fours"],
            sixes=stats["sixes"], balls_faced=stats["balls"],
            wickets=stats["wickets"], overs_bowled=overs,
            runs_conceded=stats["conceded"], dots=stats.get("dots", 0), maidens=stats.get("maidens", 0),
            was_dismissed=stats["out"], is_playing=is_xi, role=stats.get("role", "BAT"),
            catches=stats.get("catches", 0), stumpings=stats.get("stumpings", 0),
            run_outs_direct=stats.get("run_outs_direct", 0), run_outs_indirect=stats.get("run_outs_indirect", 0),
            bowled_lbw=stats.get("bowled_lbw", 0)
        )["total_points"]

    def simulate_match_samples(self, team_a, team_b, n_sims=1000,
                               pitch_class="BALANCED", bowling_attack_a=None,
                                bowling_attack_b=None, opportunities=None, ledger_sink=None, feature_states=None, wicketkeeper_b=None,
                                fielding_xi_a=None, fielding_xi_b=None, pitch_weights=None, overs_distribution=None, dew_probability=None, pitch_weights_dew=None):
        """Return aligned joint samples with explicit limitations and model source."""
        if type(n_sims) is not int or not 1 <= n_sims <= 100000:
            raise ValueError("n_sims must be an integer in [1, 100000]")
        if ledger_sink is not None and not callable(ledger_sink):
            raise ValueError('Ledger sink must be callable')
        a_ids = [p["id"] for p in team_a]
        b_ids = [p["id"] for p in team_b]
        if len(a_ids) != 11 or len(b_ids) != 11 or len(set(a_ids + b_ids)) != 22:
            raise ValueError("Require two distinct XIs")
        ba = team_a if bowling_attack_a is None else bowling_attack_a
        bb = team_b if bowling_attack_b is None else bowling_attack_b
        if not {p["id"] for p in ba} <= set(a_ids) or not {p["id"] for p in bb} <= set(b_ids):
            raise ValueError("Bowling attacks must belong to the corresponding XI")
        ids = a_ids + b_ids
        roles = {p["id"]: p["role"] for p in [*team_a, *team_b]
                 if p.get("role") in ("BAT", "BOWL", "WK", "AR")}
        for key, attack in (("A", ba), ("B", bb)):
            evidence = (opportunities or {}).get(key)
            if evidence is None:
                continue
            weights = evidence["bowling_weights"]
            if weights is not None and np.shape(weights) != (len(attack),):
                raise ValueError("Expected bowling weights aligned with attack")
            if weights is not None:
                weights = np.asarray(weights, dtype=float)
                if not np.isfinite(weights).all() or (weights < 0).any():
                    raise ValueError("Bowling weights must be finite and nonnegative")
            if "bowler_ids" in evidence and list(evidence["bowler_ids"]) != [p["id"] for p in attack]:
                raise ValueError("Bowling evidence order does not match attack")
        if n_sims >= 10 and isinstance(self.delivery_model, DeliveryModel):
            self.delivery_model.prime_innings(a_ids, list({p["id"] for p in bb}), venue=self.venue, innings=1)
            self.delivery_model.prime_innings(b_ids, list({p["id"] for p in ba}), venue=self.venue, innings=2)
        samples = np.empty((n_sims, len(ids)), dtype=float)
        traces=[]
        detailed_stats = []
        team_totals={"A": [], "B": []}
        team_wickets={"A": [], "B": []}
        winners=[]


        def scenario(side, attack, key):
            evidence=(opportunities or {}).get(key)
            if evidence is None:
                return side,None
            order=m20(evidence["batting_logits"],self.rng)
            weights=evidence["bowling_weights"]
            schedule=None if weights is None or self.spell_policy is not None else [attack[j]["id"] for j in m21(weights,self.rng,overs=self.overs_limit,cap=self.bowler_cap)]
            return [side[j] for j in order],schedule
        for i in range(n_sims):
            # Pitch/weather uncertainty: sample the pitch class per scenario from
            # caller-supplied weights (unknown conditions = this distribution,
            # never a single invented class). With a trained delivery model the
            # class is recorded but not numerically applied by that model.
            scenario_pitch = pitch_class
            if pitch_weights:
                _keys = list(pitch_weights); _w = np.asarray([pitch_weights[k] for k in _keys], dtype=float)
                if (_w < 0).any() or _w.sum() <= 0: raise ValueError("pitch_weights must be non-negative with positive sum")
                scenario_pitch = str(self.rng.choice(_keys, p=_w / _w.sum()))
            pitch_class = scenario_pitch
            # Rain/reduced-overs uncertainty: caller-supplied distribution over
            # effective overs (e.g. {20:0.8, 10:0.2}); unknown weather = caller
            # distribution, never an invented single outcome. Target revision
            # under DLS is NOT modelled (no resource table fitted).
            scenario_overs = None
            if overs_distribution:
                _ok = list(overs_distribution); _ow = np.asarray([overs_distribution[k] for k in _ok], dtype=float)
                if (_ow < 0).any() or _ow.sum() <= 0: raise ValueError("overs_distribution must be non-negative with positive sum")
                scenario_overs = int(self.rng.choice(_ok, p=_ow / _ow.sum()))
            # Dew uncertainty: sampled per scenario when probability supplied;
            # dew switches pitch sampling to pitch_weights_dew if given.
            scenario_dew = None
            if dew_probability is not None:
                if not (0.0 <= float(dew_probability) <= 1.0): raise ValueError("dew_probability must be in [0,1]")
                scenario_dew = bool(self.rng.random() < float(dew_probability))
                if scenario_dew and pitch_weights_dew:
                    _k=list(pitch_weights_dew); _w=np.asarray([pitch_weights_dew[x] for x in _k],dtype=float)
                    if (_w<0).any() or _w.sum()<=0: raise ValueError("pitch_weights_dew invalid")
                    scenario_pitch = str(self.rng.choice(_k, p=_w/_w.sum())); pitch_class = scenario_pitch
            xa,sa=scenario(team_a,ba,"A")
            xb,sb=scenario(team_b,bb,"B")
            ta={'bowling_overs':[],'dismissals':[]};tb={'bowling_overs':[],'dismissals':[]}
            _cond={"pitch_class":scenario_pitch,"dew_sampled":scenario_dew,"overs_effective":scenario_overs}
            ta["conditions"]=_cond; tb["conditions"]=_cond
            if ledger_sink is not None:
                ta['deliveries']=[];tb['deliveries']=[]
            first_states = None if feature_states is None else {pid: feature_states[pid].clone() for pid in ids}
            second_states = None if feature_states is None else {pid: feature_states[pid].clone() for pid in ids}
            if sb is None:
                card1 = self.simulate_innings(xa, bb, pitch_class=pitch_class,trace=ta,feature_states=first_states,fielding_xi=fielding_xi_b,wicketkeeper_override=wicketkeeper_b, max_overs=scenario_overs)
            else:
                card1 = self.simulate_innings(xa, bb, pitch_class=pitch_class,bowling_schedule=sb,trace=ta,feature_states=first_states,fielding_xi=fielding_xi_b,wicketkeeper_override=wicketkeeper_b, max_overs=scenario_overs)
            target = ta["runs"] + 1
            if sa is None:
                card2 = self.simulate_innings(xb, ba, target=target, pitch_class=pitch_class,trace=tb,feature_states=second_states,fielding_xi=fielding_xi_a, max_overs=scenario_overs)
            else:
                card2 = self.simulate_innings(xb, ba, target=target, pitch_class=pitch_class,bowling_schedule=sa,trace=tb,feature_states=second_states,fielding_xi=fielding_xi_a, max_overs=scenario_overs)
            detailed_stats.append({})
            team_totals["A"].append(ta["runs"])
            team_totals["B"].append(tb["runs"])
            team_wickets["A"].append(ta["wickets"])
            team_wickets["B"].append(tb["wickets"])
            winners.append("B" if tb["runs"] >= target else "TIE" if tb["runs"] == target - 1 else "A")
            for j, pid in enumerate(ids):
                st1, st2 = card1.get(pid, {}), card2.get(pid, {})
                merged = {k: st1.get(k, 0) + st2.get(k, 0) for k in
                          ["runs", "balls", "fours", "sixes", "wickets", "bowled_lbw", "overs",
                           "legal_balls", "conceded", "dots", "maidens", "catches", "stumpings",
                           "run_outs_direct", "run_outs_indirect"]}
                merged["out"] = st1.get("out", False) or st2.get("out", False)
                merged["role"] = roles.get(pid, "BAT")
                samples[i, j] = self.compute_fantasy_points(merged)
                detailed_stats[-1][pid] = merged
            if ledger_sink is not None:
                ledger_sink({"scenario_index":i,"format":self.match_format,"venue":self.venue,
                             "player_ids":ids.copy(),"innings":[ta,tb],
                             "fantasy_points":samples[i].tolist(),"rule_version":RULE_VERSION,
                             "coverage":"PARTIAL_SCORECARD_NO_FIELDING_OR_DISMISSAL_TYPES"})
                ta={k:v for k,v in ta.items() if k!="deliveries"}
                tb={k:v for k,v in tb.items() if k!="deliveries"}
            traces.append([ta,tb])
        return {"player_ids": ids, "samples": samples,"traces":traces, "player_stats": detailed_stats,
                "team_totals": team_totals, "wickets": team_wickets, "winners": winners, "status": "RESEARCH_UNCALIBRATED",
                "mean_points_mcse": (samples.std(axis=0, ddof=1) / np.sqrt(n_sims)).tolist() if n_sims > 1 else None,
                "delivery_ledgers_audited": n_sims if ledger_sink is not None else 0,
                "delivery_model": "CALLER_SUPPLIED" if self.delivery_model else "FIXED_PRIOR",
                "rule_version": RULE_VERSION,
                "coverage": "PARTIAL_SCORECARD_NO_FIELDING_OR_DISMISSAL_TYPES"}

    def simulate_match_distribution(self, team_a, team_b, n_sims=1000,
                                    pitch_class="BALANCED"):
        """Compatibility summary of joint research samples; not calibrated probabilities."""
        result = self.simulate_match_samples(team_a, team_b, n_sims, pitch_class)
        summary = {}
        for pid, arr in zip(result["player_ids"], result["samples"].T):
            summary[pid] = {
                "expected_pts": round(float(np.mean(arr)), 1),
                "volatility_sigma": round(float(np.std(arr)), 1),
                "p95_ceiling": round(float(np.percentile(arr, 95)), 1),
                "boom_rate_pct": round(float(np.mean(arr >= 60.0)) * 100, 1),
                "bust_rate_pct": round(float(np.mean(arr <= 12.0)) * 100, 1)
            }
        return summary
