"""Bankroll & entry sizing for GL slates (Thinking-in-Bets / Success-Equation fix).

Decision-quality layer on top of lineup research: given bankroll, entry fee,
field size and an optional MODELLED top-1 probability, recommend how many
entries to buy (fractional Kelly, capped by a per-slate bankroll fraction).
Without a modelled probability it defaults to the field-implied probability
(1/field_size = no edge) and therefore recommends the minimum - edge must be
earned, never assumed. Research framing only - not financial advice.
"""


def kelly_fraction(p_win, payout_multiple):
    """Full-Kelly fraction for a bet paying (multiple-1):1 net."""
    if not (0 < p_win < 1) or payout_multiple <= 1:
        return 0.0
    b = payout_multiple - 1.0
    return max(0.0, (b * p_win - (1 - p_win)) / b)


def recommend_entries(bankroll, entry_fee, *, field_size=10000, modelled_top1_prob=None,
                      max_bankroll_fraction=0.05, kelly_multiplier=0.25, max_entries=100):
    if bankroll <= 0 or entry_fee <= 0 or field_size < 1:
        raise ValueError("bankroll, entry_fee > 0 and field_size >= 1 required")
    if not (0 < max_bankroll_fraction <= 1):
        raise ValueError("max_bankroll_fraction must be in (0,1]")
    p = float(modelled_top1_prob) if modelled_top1_prob is not None else 1.0 / field_size
    if not (0 < p < 1):
        raise ValueError("modelled_top1_prob must be in (0,1)")
    # payout multiple approximated by field size (winner-take-most GL); caller
    # may override via a modelled prob that already encodes the edge.
    f = kelly_fraction(p, payout_multiple=float(field_size)) * kelly_multiplier
    by_kelly = int(bankroll * f // entry_fee) if f > 0 else 0
    by_cap = int(bankroll * max_bankroll_fraction // entry_fee)
    entries = max(0, min(by_kelly, by_cap, max_entries))
    return {
        "entries_recommended": entries,
        "stake": entries * entry_fee,
        "stake_fraction_of_bankroll": (entries * entry_fee) / bankroll,
        "assumed_top1_probability": p,
        "probability_source": "MODELLED" if modelled_top1_prob is not None else "FIELD_IMPLIED_NO_EDGE",
        "expected_entries_to_first_top1": 1.0 / p,
        "prob_at_least_one_top1_in_slate": 1.0 - (1.0 - p) ** entries if entries else 0.0,
        "note": "fractional Kelly capped per-slate; GL variance is extreme - most slates lose even with edge (Mauboussin/Duke framing). Research only, not financial advice.",
    }
