#!/usr/bin/env python3
"""Fetch live matchday news snapshot -> data/matchday_news.json.

Usage: python scripts/fetch_matchday_news.py [--competition "IPL 2026"]
Roster names are taken from gl_engine/intelligence/player_styles.csv when present so items
are matched to known players by name.
"""
import csv, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from gl_engine.intelligence.matchday_news import fetch_matchday_news, save_snapshot


def main():
    comp = "IPL T20"
    for i, a in enumerate(sys.argv):
        if a == "--competition" and i + 1 < len(sys.argv):
            comp = sys.argv[i + 1]
    roster = []
    p = ROOT / "gl_engine/intelligence/player_styles.csv"
    if p.exists():
        roster = [r["name"] for r in csv.DictReader(open(p, newline=""))]
    queries = [f"{comp} injury update ruled out",
               f"{comp} team news playing XI toss",
               f"{comp} player returns fitness doubtful",
               "T20 cricket injury news"]
    result = fetch_matchday_news(queries, roster)
    ok = [r for r in result["records"] if "title" in r]
    inj = [r for r in ok if r["categories"]]
    print(f"fetched_at={result['fetched_at']} items={len(ok)} categorised={len(inj)} "
          f"errors={sum(1 for r in result['records'] if 'fetch_error' in r)}")
    for r in inj[:10]:
        print("-", r["categories"], r["title"][:110], "|", r["published_at"])
    print("saved", save_snapshot(result, ROOT / "data/matchday_news.json"))


if __name__ == "__main__":
    main()
