"""
STRIKE//OS PRO - Dream11 Ownership Modeling & GPP Leverage Engine
Addresses the primary structural gap in fantasy cricket optimization:
Modeling public ownership psychology (Recency Bias, Marquee Fame, Role Safety, Price Anchoring)
and calculating exact GPP Tournament Leverage = Optimal Win Rate % - Projected Ownership %.
"""

from typing import List, Dict, Any, Optional
import math
import numpy as np


class OwnershipLeverageModel:
    """Models public Dream11 ownership distribution and identifies high-leverage GPP pivots."""

    # Well-known international marquee players who command natural public chalk bias
    MARQUEE_SUPERSTARS = {
        "virat kohli": 1.45,
        "rohit sharma": 1.40,
        "suryakumar yadav": 1.35,
        "jasprit bumrah": 1.40,
        "hardik pandya": 1.35,
        "abhishek sharma": 1.30,
        "glenn maxwell": 1.30,
        "travis head": 1.35,
        "pat cummins": 1.25,
        "mitchell starc": 1.25,
        "babar azam": 1.40,
        "shaheen afridi": 1.30,
        "mohammad rizwan": 1.30,
        "jos buttler": 1.35,
        "jofra archer": 1.25,
        "rashid khan": 1.45,
        "rahmanullah gurbaz": 1.25,
        "smriti mandhana": 1.40,
        "harmanpreet kaur": 1.35,
        "deepti sharma": 1.30,
        "alyssa healy": 1.35,
        "ellyse perry": 1.40
    }

    def __init__(
        self,
        weight_projection: float = 0.45,
        weight_price: float = 0.20,
        weight_recency: float = 0.25,
        weight_fame: float = 0.10
    ):
        self.w_proj = weight_projection
        self.w_price = weight_price
        self.w_recency = weight_recency
        self.w_fame = weight_fame

    def estimation_metadata(self):
        from .ownership_status import ownership_estimation_status
        # This instance still uses the generic rule-based prior. The
        # Hero11 historical model belongs to the generated-contest path.
        return {**ownership_estimation_status(),
                "status": "HEURISTIC_UNCALIBRATED_NOT_ML_MODEL",
                "ownership_source": "RULE_BASED_PRIOR",
                "method": "softmax heuristic; no learned ownership calibration in this estimator",
                "historical_model_active": False}

    def activate_trained_candidate(self, candidate):
        raise NotImplementedError(
            "A trained ownership candidate must be registered from a verified model artifact, "
            "its evaluation evidence and a real inference adapter before activation."
        )

    def predict_ownership(
        self,
        players: List[Dict[str, Any]],
        target_sum_pct: float = 1100.0  # 11 players per lineup * 100%
    ) -> List[Dict[str, Any]]:
        """Preserve observed ownership, or return an explicitly uncalibrated heuristic prior.

        Heuristic rows are not measured public ownership and must not be presented as such.
        """
        if not players:
            return []
        if not math.isfinite(target_sum_pct) or target_sum_pct < 0:
            raise ValueError("Ownership target must be finite and nonnegative")
        known_statuses = {"HEURISTIC_UNCALIBRATED_NOT_ML_MODEL", "CALLER_SUPPLIED_UNVERIFIED"}
        if any(p.get("ownership_estimation_status") is not None for p in players):
            if not all(p.get("ownership_estimation_status") in known_statuses for p in players):
                raise ValueError("Mixed or unknown ownership provenance requires complete normalization")
            normalized = []
            for p in players:
                try:
                    supplied = float(p["projected_ownership"] if p.get("projected_ownership") is not None else p["predicted_ownership"] if p.get("predicted_ownership") is not None else p["ownership"])
                except (KeyError, TypeError, ValueError) as exc:
                    raise ValueError("Normalized ownership must be complete, finite and within 0-100%") from exc
                if not math.isfinite(supplied) or not 0 <= supplied <= 100:
                    raise ValueError("Normalized ownership must be complete, finite and within 0-100%")
                normalized.append({**p, "projected_ownership": supplied})
            return normalized
        has_supplied = [p.get("ownership") is not None or p.get("predicted_ownership") is not None or (p.get("ownership_available") is True and p.get("projected_ownership") is not None) for p in players]
        if any(has_supplied):
            if not all(has_supplied):
                raise ValueError("Caller-supplied ownership must be complete, finite and within 0-100% for every player")
            supplied_rows = []
            for p in players:
                if p.get("ownership_available") is False and p.get("ownership") is not None and p.get("projected_ownership") is not None:
                    raise ValueError("Input contains contradictory ownership availability and values")
                supplied = p.get("projected_ownership") if p.get("ownership_available") is True else None
                if supplied is None:
                    supplied = p.get("predicted_ownership")
                if supplied is None:
                    supplied = p.get("ownership")
                try:
                    supplied = float(supplied)
                except (TypeError, ValueError) as exc:
                    raise ValueError("Caller-supplied ownership must be complete, finite and within 0-100% for every player") from exc
                if not math.isfinite(supplied) or not 0 <= supplied <= 100:
                    raise ValueError("Caller-supplied ownership must be complete, finite and within 0-100% for every player")
                p_copy = dict(p)
                p_copy["projected_ownership"] = supplied
                p_copy["ownership_estimation_status"] = "CALLER_SUPPLIED_UNVERIFIED"
                supplied_rows.append(p_copy)
            return supplied_rows

        weights = {
            "projection": self.w_proj, "price": self.w_price,
            "recency": self.w_recency, "fame": self.w_fame,
        }
        status = "HEURISTIC_UNCALIBRATED_NOT_ML_MODEL"
        raw_logits = []
        for p in players:
            name_lower = p.get("name", "").lower()
            proj_pts = float(p.get("projected_points", 35.0))
            credits = float(p.get("credits", 8.0))
            recent_form = float(p.get("last_match_pts", proj_pts))  # Recency proxy
            role = p.get("role", "BAT").upper()

            # 1. Fame multiplier
            fame_mult = 1.0
            for star_name, mult in self.MARQUEE_SUPERSTARS.items():
                if star_name in name_lower:
                    fame_mult = mult
                    break

            # 2. Role convenience bias: All-rounders have higher casual ownership floor
            role_bias = 1.15 if role == "AR" else (1.05 if role == "WK" else 1.0)

            # 3. Compute latent pick utility
            # Normalize projection to ~0-1 range
            norm_proj = proj_pts / 60.0
            # Price anchor: high credits create perceived "must-have" bias
            norm_price = (credits - 7.0) / 3.0
            # Recency bias: recent boom (>60 pts) creates massive public chase
            norm_recency = (recent_form / 60.0) * 1.25

            utility = (
                weights["projection"] * norm_proj +
                weights["price"] * norm_price +
                weights["recency"] * norm_recency
            ) * fame_mult * role_bias

            raw_logits.append(utility)

        # Fixed heuristic temperature; it has not been calibrated to observed ownership.
        logits_arr = np.array(raw_logits)
        temp = 0.55  # Controls dispersion of ownership
        exp_logits = np.exp((logits_arr - np.max(logits_arr)) / temp)
        probs = exp_logits / np.sum(exp_logits)

        # Allocate from the desired total without flattening the heuristic's relative weights.
        cap = min(92.0, target_sum_pct)
        desired = target_sum_pct
        active = np.ones(len(players), dtype=bool)
        predicted_ownerships = np.zeros(len(players))
        for _ in range(len(players)):
            active_probs = probs[active]
            if float(np.sum(active_probs)) <= 0 or desired <= 0:
                break
            proposed = active_probs / np.sum(active_probs) * desired
            over_cap = proposed > cap
            if not np.any(over_cap):
                predicted_ownerships[active] = proposed
                break
            active_indices = np.flatnonzero(active)
            capped_indices = active_indices[over_cap]
            predicted_ownerships[capped_indices] = cap
            desired -= cap * len(capped_indices)
            active[capped_indices] = False

        enriched = []
        for idx, p in enumerate(players):
            p_copy = dict(p)
            p_copy["projected_ownership"] = round(float(predicted_ownerships[idx]), 1)
            p_copy["ownership_estimation_status"] = status
            enriched.append(p_copy)

        return enriched

    def compute_gpp_leverage(
        self,
        players: List[Dict[str, Any]],
        optimal_roster_rates: Dict[str, float]
    ) -> List[Dict[str, Any]]:
        """Calculates Tournament Leverage:
        Leverage = Optimal Rate % (from simulations) - Projected Public Ownership %
        
        Leverage Classifications:
        - HIGH_LEVERAGE_GOLDMINE: Leverage > +8.0% (Under-owned elite performers)
        - POSITIVE_LEVERAGE: Leverage between +2.0% and +8.0%
        - FAIR_CHALK: Leverage between -5.0% and +2.0%
        - CHALK_TRAP: Leverage < -12.0% (Massively over-owned relative to winning ceiling)
        """
        results = []
        for p in players:
            pid = p.get("id") or p.get("name")
            p_name = p.get("name", "Unknown")
            own = float(p.get("projected_ownership", 30.0))
            opt_rate = float(optimal_roster_rates.get(pid, optimal_roster_rates.get(p_name, own * 0.9)))

            leverage = round(opt_rate - own, 1)

            if leverage >= 8.0:
                tag = "HIGH_LEVERAGE_GOLDMINE"
                recommendation = "Aggressively Overweight in Multi-Entry GPP (+25% over field)"
            elif leverage >= 2.0:
                tag = "POSITIVE_LEVERAGE"
                recommendation = "Core Exposure with Positive Expected Edge"
            elif leverage >= -8.0:
                tag = "FAIR_VALUE"
                recommendation = "Match Public Ownership (Neutral Exposure)"
            elif leverage >= -15.0:
                tag = "MODERATE_FADE"
                recommendation = "Underweight: Find Lower-Owned Pivots in same price tier"
            else:
                tag = "CHALK_TRAP"
                recommendation = "Aggressive Fade: Ranks highly duplicated, low solo win equity"

            results.append({
                "id": pid,
                "name": p_name,
                "team": p.get("team"),
                "role": p.get("role"),
                "credits": p.get("credits"),
                "projected_ownership_pct": own,
                "optimal_win_rate_pct": opt_rate,
                "gpp_leverage_pct": leverage,
                "classification": tag,
                "gpp_strategy": recommendation
            })

        # Sort by GPP leverage descending
        results.sort(key=lambda x: x["gpp_leverage_pct"], reverse=True)
        return results

    def find_direct_pivots(
        self,
        chalk_player: Dict[str, Any],
        candidate_pivots: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Identifies direct differential pivots in the same credit bracket (+/- 1.0 Cr)
        and same or complementary role to maximize tournament uniqueness.
        """
        c_price = chalk_player.get("credits", 8.5)
        c_role = chalk_player.get("role", "BAT")
        c_name = chalk_player.get("name", "")

        pivots = []
        for p in candidate_pivots:
            if p.get("name") == c_name:
                continue
            price_diff = abs(p.get("credits", 8.5) - c_price)
            if price_diff <= 1.5:
                # Same role or AR equivalent
                if p.get("role") == c_role or (c_role in ["BAT", "BOWL"] and p.get("role") == "AR"):
                    own_savings = chalk_player.get("projected_ownership", 60.0) - p.get("projected_ownership", 20.0)
                    if own_savings > 15.0:
                        pivots.append({
                            "pivot_name": p.get("name"),
                            "role": p.get("role"),
                            "credits": p.get("credits"),
                            "ownership": p.get("projected_ownership"),
                            "ownership_reduction": round(own_savings, 1),
                            "projected_pts": p.get("projected_points"),
                            "rationale": f"Direct swap for {c_name} shedding {round(own_savings, 1)}% public chalk."
                        })

        pivots.sort(key=lambda x: x["ownership_reduction"], reverse=True)
        return pivots[:3]

