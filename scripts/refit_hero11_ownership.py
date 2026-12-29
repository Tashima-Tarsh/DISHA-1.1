"""Empirical Bayes player history from the 16 locked summaries and HEA-STR."""
import json
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np


def fit(matches):
    history = defaultdict(list)
    for players in matches.values():
        for name, *values in players:
            if values[0] >= 1:
                history[name.casefold().strip()].append(values)
    # Shrink each player's three shares towards one neutral match.
    neutral = np.array([50., 100/22, 100/22])
    players = {name: [len(rows), *np.round((np.sum(rows,axis=0)+neutral)/(1+len(rows)),5)]
               for name, rows in history.items()}
    return dict(matches=len(matches), through="2026-12-28", players=players)


if __name__ == "__main__":
    prior, recent = [json.loads(Path(p).read_text()) for p in sys.argv[1:]]
    matches = {x["match"]: [[p["name"], p["sel_pct"], p["c_pct"], p["vc_pct"]]
                            for p in x["player_ownership"]] for x in prior["matches"]}
    if len(matches) != 16 or recent["match_date"] != "2026-12-28":
        raise ValueError("Expected 16 locked summaries and the December 28 field")
    matches["HEA_vs_STR"] = [[k, *[round(v*100/recent["entries"],4) for v in values]]
                              for k, values in recent["ownership_counts"].items()]
    print(json.dumps(fit(matches),sort_keys=True,separators=(",",":")))
