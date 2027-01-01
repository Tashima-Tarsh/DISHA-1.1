"""Live confirmed batting-order override helper (no hardcoded players/venues).

Prevents stale historical ``batting_logits`` (small ``bat_innings`` samples)
from misclassifying a confirmed top-order batter/opener as a middle-order
hitter during post-toss simulation.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np


def validate_confirmed_batting_order(order: Sequence[str], xi_ids: Sequence[str]) -> list[str]:
    """Validate that a confirmed batting-order prefix has unique XI members."""
    cleaned = [str(pid).strip() for pid in order]
    if not cleaned or len(cleaned) > len(xi_ids):
        raise ValueError("confirmed_batting_order length must be between 1 and XI size")
    if len(set(cleaned)) != len(cleaned):
        raise ValueError("confirmed_batting_order must contain unique player IDs")
    xi_set = set(xi_ids)
    if None not in xi_set and not set(cleaned) <= xi_set:
        unknown = sorted(set(cleaned) - xi_set)
        raise ValueError(f"confirmed_batting_order contains non-XI player IDs: {unknown}")
    return cleaned


def apply_confirmed_batting_order(
    ids: Sequence[str],
    logits: np.ndarray,
    confirmed_order: Sequence[str],
    *,
    slot_confidence: float = 0.92,
) -> np.ndarray:
    """Override the top ``len(confirmed_order)`` batting-order slots in ``logits``.

    Confirmed players receive probability ``slot_confidence`` at their confirmed
    position (remaining mass spread smoothly over the other slots). Unconfirmed
    players keep their relative historical preference across the remaining open
    slots ``len(confirmed_order)..10``.
    """
    n = len(ids)
    arr = np.asarray(logits, dtype=float)
    if arr.shape != (n, n) or not np.isfinite(arr).all():
        raise ValueError(f"logits must be finite ({n}, {n}) array")
    if not (0.5 < float(slot_confidence) < 1.0):
        raise ValueError("slot_confidence must be in (0.5, 1.0)")

    order = validate_confirmed_batting_order(confirmed_order, ids)
    k = len(order)
    id_to_idx = {pid: idx for idx, pid in enumerate(ids)}
    confirmed_slots = {id_to_idx[pid]: slot for slot, pid in enumerate(order)}

    # Softmax historical logits so relative ordering for unconfirmed players is preserved.
    shifted = arr - np.max(arr, axis=1, keepdims=True)
    prior_probs = np.exp(shifted)
    prior_probs /= np.sum(prior_probs, axis=1, keepdims=True)

    out_probs = np.zeros_like(prior_probs)
    eps = 1e-6
    for i in range(n):
        if i in confirmed_slots:
            slot = confirmed_slots[i]
            rem_mass = 1.0 - float(slot_confidence)
            if n > 1:
                out_probs[i, :] = rem_mass / (n - 1)
            out_probs[i, slot] = float(slot_confidence)
        elif k < n:
            # Push unconfirmed players strictly behind the confirmed slots.
            tail_w = np.maximum(prior_probs[i, k:], eps)
            tail_w /= np.sum(tail_w)
            head_mass = 1e-3
            out_probs[i, :k] = head_mass / k
            out_probs[i, k:] = (1.0 - head_mass) * tail_w
        else:
            out_probs[i, :] = prior_probs[i, :]

    return np.log(np.maximum(out_probs, eps))
