"""Player handedness/style registry (backend).

Loads data/player_styles.csv (name -> batting_hand L/R, bowling_style in the
spec taxonomy, with per-row source provenance). Unknown players return None
fields - handedness is never guessed. `apply_styles` annotates lineup dicts
with the opt-in keys the simulator/delivery features consume:
batting_hand, bowling_hand (derived from bowling_style prefix), bowling_style.
"""
import csv
from pathlib import Path

_CACHE = None


def _path():
    return Path(__file__).resolve().parents[2] / "data" / "player_styles.csv"


def load_player_styles(path=None):
    global _CACHE
    if path is None and _CACHE is not None:
        return _CACHE
    p = Path(path) if path else _path()
    out = {}
    if p.exists():
        for r in csv.DictReader(open(p, newline="")):
            out[r["name"]] = {"batting_hand": r["batting_hand"] or None,
                              "bowling_style_raw": r.get("bowling_style_raw", ""),
                              "bowling_style": r.get("bowling_style") or None,
                              "source": r.get("source", ""), "source_url": r.get("source_url", "")}
    if path is None:
        _CACHE = out
    return out


def get_player_style(name, *, path=None):
    styles = load_player_styles(path)
    hit = styles.get(name)
    if hit:
        return hit
    # try dropping leading initials ("A Ashish Reddy" -> "Ashish Reddy")
    parts = (name or "").split()
    while len(parts) > 2 and len(parts[0]) <= 2:
        parts = parts[1:]
        hit = styles.get(" ".join(parts))
        if hit:
            return hit
    return {"batting_hand": None, "bowling_style": None, "bowling_style_raw": "",
            "source": "unknown_not_in_registry", "source_url": ""}


def apply_styles(lineup, *, path=None):
    """Annotate lineup player dicts (in place + returned) with style keys.

    Only known values are set; unknown players get no invented keys, so the
    simulator omits handedness features for them (uncertainty, not zero).
    """
    for p in lineup:
        st = get_player_style(p.get("name") or p.get("id", ""), path=path)
        if st["batting_hand"]:
            p["batting_hand"] = st["batting_hand"]
        if st["bowling_style"]:
            p["bowling_style"] = st["bowling_style"]
            p["bowling_hand"] = "L" if st["bowling_style"].startswith("LA") else "R"
    return lineup
