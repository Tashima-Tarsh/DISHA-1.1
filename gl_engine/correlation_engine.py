"""Empirical correlation engine for DISHA 1.1 Grand League.

All statistics are computed from ALIGNED simulation draws (rows = trajectories,
columns = players in a fixed order) via numpy / joint_statistics. No hardcoded
pair coefficients, tail multipliers, or assumed signs exist in this module.
The previous rule-based values were removed because they fabricated evidence.

Fail-closed contract: without aligned samples this engine raises ValueError
instead of inventing a correlation matrix.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from .intelligence.joint_statistics import spearman_matrix


@dataclass
class PlayerCorrelation:
    player_id_1: str
    player_id_2: str
    player_name_1: str
    player_name_2: str
    pearson_correlation: Optional[float]
    rank_correlation: Optional[float]
    conditional_covariance: Optional[float]
    upper_tail_dependence: Optional[float]   # empirical P(both >= q90) / P(j >= q90)
    lower_tail_dependence: Optional[float]   # empirical P(both <= q10) / P(j <= q10)
    joint_ceiling_probability: Optional[float]  # empirical P(both >= q90)
    joint_failure_probability: Optional[float]  # empirical P(both <= q10)
    tactical_explanation: str
    historical_evidence: str
    model_uncertainty: float  # Monte-Carlo scale ~1/sqrt(n_draws), capped at 1


@dataclass
class CorrelationMatrix:
    match_id: str
    player_ids: List[str]
    correlation_matrix: Dict[str, Dict[str, Optional[float]]]
    conditional_covariance: Dict[str, Dict[str, Optional[float]]]
    upper_tail_dependence: Dict[str, Dict[str, Optional[float]]]
    correlations: List[PlayerCorrelation]
    generated_at: str
    data_quality: float  # fraction of pairs with a defined correlation

    def get_correlation(self, pid1: str, pid2: str) -> Optional[float]:
        if pid1 == pid2:
            return 1.0
        v = self.correlation_matrix.get(pid1, {}).get(pid2)
        return v if v is not None else self.correlation_matrix.get(pid2, {}).get(pid1)

    def is_valid_matrix(self) -> bool:
        try:
            n = len(self.player_ids)
            matrix = np.zeros((n, n))
            for i, a in enumerate(self.player_ids):
                for j, b in enumerate(self.player_ids):
                    v = self.get_correlation(a, b)
                    if v is None:
                        return False
                    matrix[i, j] = v
            return bool(np.all(np.linalg.eigvalsh(matrix) >= -1e-6))
        except Exception:
            return False


def _samples_from_results(simulation_results, player_ids):
    """Extract an aligned (draws x players) array from dict/object results."""
    if simulation_results is None:
        return None
    rows = []
    for r in simulation_results:
        if isinstance(r, dict):
            pt = r.get("player_points") or r.get("points") or r.get("scores") or r
        else:
            pt = getattr(r, "player_points", None) or getattr(r, "points", None) or getattr(r, "scores", None)
        if not isinstance(pt, dict) or any(p not in pt for p in player_ids):
            raise ValueError("simulation_results must carry a point value for every player in every draw")
        rows.append([float(pt[p]) for p in player_ids])
    if len(rows) < 2:
        raise ValueError("At least two aligned draws required")
    return np.asarray(rows, dtype=float)


class CorrelationEngine:
    """Builds empirical pair statistics from aligned fantasy-point draws."""

    def __init__(self, seed: Optional[int] = None):
        self.seed = seed  # recorded for provenance; no randomness is generated here

    def build_correlation_matrix(
        self,
        match_intelligence: Any = None,
        matchup_data: Any = None,
        simulation_results: Optional[Sequence[Any]] = None,
        *,
        samples: Any = None,
        player_ids: Optional[Sequence[str]] = None,
    ) -> CorrelationMatrix:
        if player_ids is not None:
            ids = list(player_ids)
        elif match_intelligence is not None and getattr(match_intelligence, "players", None):
            ids = list(match_intelligence.players.keys())
        else:
            raise ValueError("player_ids or match_intelligence.players required")
        x = np.asarray(samples, dtype=float) if samples is not None else _samples_from_results(simulation_results, ids)
        if x is None:
            raise ValueError(
                "Aligned simulation samples required: pass samples= (draws x players) or "
                "simulation_results with per-player points. Hardcoded correlation "
                "coefficients were removed; this engine does not invent correlations.")
        if x.ndim != 2 or x.shape[1] != len(ids) or len(x) < 2 or not np.isfinite(x).all():
            raise ValueError("samples must be finite, >=2 aligned draws x len(player_ids)")

        names = {}
        if match_intelligence is not None:
            for pid in ids:
                p = match_intelligence.players.get(pid)
                names[pid] = getattr(p, "player_name", pid) if p else pid
        else:
            names = {p: p for p in ids}

        spear = spearman_matrix(x)
        cov = np.cov(x, rowvar=False, ddof=1) if len(ids) > 1 else np.zeros((1, 1))
        std = np.sqrt(np.diag(cov))
        hi = np.quantile(x, 0.9, axis=0)
        lo = np.quantile(x, 0.1, axis=0)
        hit_hi = x >= hi
        hit_lo = x <= lo
        n = len(x)

        corr_matrix: Dict[str, Dict[str, Optional[float]]] = {a: {b: (1.0 if a == b else None) for b in ids} for a in ids}
        cond_cov: Dict[str, Dict[str, Optional[float]]] = {a: {b: (float(cov[i, i]) if a == b else None) for j, b in enumerate(ids)} for i, a in enumerate(ids)}
        utail: Dict[str, Dict[str, Optional[float]]] = {a: {b: (1.0 if a == b else None) for b in ids} for a in ids}
        correlations: List[PlayerCorrelation] = []
        defined = 0
        for i, a in enumerate(ids):
            for j, b in enumerate(ids):
                if i >= j:
                    continue
                pearson = float(np.clip(cov[i, j] / (std[i] * std[j]), -1, 1)) if std[i] > 0 and std[j] > 0 else None
                sp = spear[i][j]
                joint_hi = int(np.count_nonzero(hit_hi[:, i] & hit_hi[:, j])) / n
                joint_lo = int(np.count_nonzero(hit_lo[:, i] & hit_lo[:, j])) / n
                denom_hi = float(hit_hi[:, j].mean())
                denom_lo = float(hit_lo[:, j].mean())
                utd = joint_hi / denom_hi if denom_hi > 0 else None
                ltd = joint_lo / denom_lo if denom_lo > 0 else None
                corr_matrix[a][b] = corr_matrix[b][a] = pearson
                cond_cov[a][b] = cond_cov[b][a] = float(cov[i, j])
                utail[a][b] = utail[b][a] = utd
                if pearson is not None:
                    defined += 1
                expl = ("undefined correlation (constant column in aligned draws)"
                        if pearson is None else
                        f"empirical Pearson r={pearson:.3f}, Spearman={sp if sp is None else round(sp,3)} "
                        f"from {n} aligned draws; descriptive, not causal")
                correlations.append(PlayerCorrelation(
                    player_id_1=a, player_id_2=b,
                    player_name_1=names[a], player_name_2=names[b],
                    pearson_correlation=pearson, rank_correlation=sp,
                    conditional_covariance=float(cov[i, j]),
                    upper_tail_dependence=utd, lower_tail_dependence=ltd,
                    joint_ceiling_probability=joint_hi, joint_failure_probability=joint_lo,
                    tactical_explanation=expl,
                    historical_evidence="aligned simulated draws (descriptive; historical pair validation not established)",
                    model_uncertainty=float(min(1.0, 1.0 / np.sqrt(n))),
                ))

        total_pairs = len(ids) * (len(ids) - 1) // 2
        return CorrelationMatrix(
            match_id=getattr(match_intelligence, "match_id", "aligned-samples") if match_intelligence else "aligned-samples",
            player_ids=ids, correlation_matrix=corr_matrix,
            conditional_covariance=cond_cov, upper_tail_dependence=utail,
            correlations=correlations,
            generated_at=__import__("datetime").datetime.now().isoformat(),
            data_quality=defined / total_pairs if total_pairs else 1.0,
        )

    # Back-compat wrappers: empirical matrices from complete draws are PSD by
    # construction; these no longer fabricate or alter values.
    def enforce_positive_semidefinite(self, matrix: CorrelationMatrix) -> CorrelationMatrix:
        return matrix

    def _enforce_psd(self, matrix, player_ids):  # retained name, intentionally no-op
        return None


_engine: Optional[CorrelationEngine] = None


def get_correlation_engine(seed: Optional[int] = None) -> CorrelationEngine:
    global _engine
    if _engine is None or seed is not None:
        _engine = CorrelationEngine(seed=seed)
    return _engine
