"""Executable classification helpers for rules R032-R035 and R071-R082.

Consumes verified batting handedness and bowling style labels (e.g. from the
Cricbuzz-verified BBL style table) and never invents missing attributes.
"""
from __future__ import annotations


def batter_hand(batting_style: str | None) -> str | None:
    """Return ``'LHB'`` or ``'RHB'`` from a verified batting-style string."""
    if not batting_style:
        return None
    text = batting_style.strip().lower()
    if "left" in text:
        return "LHB"
    if "right" in text:
        return "RHB"
    return None


def bowler_category(bowling_style: str | None) -> str | None:
    """Return ``'L_PACE'``, ``'R_PACE'``, ``'L_SPIN'``, or ``'R_SPIN'``."""
    if not bowling_style:
        return None
    text = bowling_style.strip().lower()
    is_left = "left" in text
    if any(token in text for token in ("fast", "medium")):
        return "L_PACE" if is_left else "R_PACE"
    if any(token in text for token in ("offbreak", "legbreak", "orthodox", "chinaman", "wrist", "spin")):
        return "L_SPIN" if is_left else "R_SPIN"
    return None


def opening_pair_handedness(style_a: str | None, style_b: str | None) -> str | None:
    """Classify R032-R035 opening pair handedness (LHB-LHB, LHB-RHB, RHB-RHB)."""
    ha, hb = batter_hand(style_a), batter_hand(style_b)
    if not ha or not hb:
        return None
    return "-".join(sorted((ha, hb)))


def matchup_category(batting_style: str | None, bowling_style: str | None) -> str | None:
    """Classify R071-R082 batter-hand vs bowler-style matchup bucket."""
    bh = batter_hand(batting_style)
    bc = bowler_category(bowling_style)
    if not bh or not bc:
        return None
    return f"{bh}_vs_{bc}"
