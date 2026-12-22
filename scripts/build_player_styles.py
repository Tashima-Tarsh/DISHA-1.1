#!/usr/bin/env python3
"""Build gl_engine/intelligence/player_styles.csv: player name -> batting hand + bowling style.

Sources (in priority order):
1. In-repo researched data: data/research/dc_vs_sw/players.csv (59 players,
   batting_style/bowling_style columns supplied by the project).
2. Wikipedia REST API infobox wikitext (`| batting = ...`, `| bowling = ...`)
   fetched in batches of 50 titles. Players with no Wikipedia page remain
   UNKNOWN - never guessed.

Usage: python scripts/build_player_styles.py [--skip-wiki]
"""
import csv, json, re, sys, time, urllib.parse, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "gl_engine/intelligence/player_styles.csv"


def archive_names():
    names = set()
    for zpath in ("data/cricsheet/ipl_json.zip", "data/cricsheet/bbl_json.zip"):
        z = zipfile.ZipFile(ROOT / zpath)
        for n in z.namelist():
            if n.endswith(".json"):
                d = json.loads(z.read(n))
                for v in d.get("info", {}).get("players", {}).values():
                    names.update(v if isinstance(v, list) else [v])
    return sorted(names)


def norm_hand(raw):
    r = (raw or "").lower()
    if "left" in r:
        return "L"
    if "right" in r:
        return "R"
    return None


def norm_style(raw):
    r = (raw or "").lower()
    if "left-arm wrist" in r or "chinaman" in r:
        return "LAWristSpin"
    if "left-arm orthodox" in r or "slow left-arm" in r:
        return "LAOrthodox"
    if "legbreak" in r or "leg break" in r or "legspin" in r or "leg-spin" in r:
        return "LegSpin"
    if "off break" in r or "offbreak" in r or "off spin" in r or "off-spin" in r or "offspinner" in r:
        return "OffSpin"
    if "left-arm" in r and ("fast" in r or "medium" in r or "pace" in r):
        return "LAPace"
    if "right-arm" in r and ("fast" in r or "medium" in r or "pace" in r):
        return "RHPace"
    if "medium-fast" in r or "fast-medium" in r:
        return "RHPace" if "right" in r else "LAPace"
    return None


def wiki_batch(titles):
    q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content",
                                "rvslots": "main", "format": "json", "titles": "|".join(titles)})
    req = urllib.request.Request(f"https://en.wikipedia.org/w/api.php?{q}", headers={"User-Agent": "DISHA-player-styles/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def title_variants(name):
    vs = [name]
    parts = name.split()
    while len(parts) > 2 and len(parts[0]) <= 2:  # strip initials e.g. "A Ashish Reddy"
        parts = parts[1:]
        vs.append(" ".join(parts))
    return vs


def main():
    skip_wiki = "--skip-wiki" in sys.argv
    rows = {}
    src_csv = ROOT / "data/research/dc_vs_sw/players.csv"
    if src_csv.exists():
        for r in csv.DictReader(open(src_csv, newline="")):
            rows[r["full_name"]] = {"name": r["full_name"], "batting_hand": norm_hand(r.get("batting_style")),
                                   "bowling_style_raw": r.get("bowling_style", ""), "bowling_style": norm_style(r.get("bowling_style")),
                                   "source": "in-repo data/research/dc_vs_sw/players.csv", "source_url": ""}
    names = archive_names()
    print(f"archive players: {len(names)}; in-repo styles: {len(rows)}")
    if not skip_wiki:
        queries, mapping = [], {}
        for nm in names:
            for v in title_variants(nm):
                queries.append(v)
        found = 0
        for i in range(0, len(queries), 50):
            batch = queries[i:i + 50]
            data = None
            for attempt in range(6):
                try:
                    data = wiki_batch(batch); break
                except Exception as e:
                    if "429" in str(e) or "Too Many" in str(e):
                        time.sleep(15 * (attempt + 1)); continue
                    print("batch failed", i, e); break
            if data is None:
                continue
            pages = data.get("query", {}).get("pages", {})
            by_title = {p.get("title"): p for p in pages.values()}
            norm = data.get("query", {}).get("normalized", [])
            redir = {x["to"]: x["from"] for x in data.get("query", {}).get("redirects", [])}
            for title, page in by_title.items():
                if "missing" in page:
                    continue
                text = page.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")
                mb = re.search(r"\|\s*batting\s*=\s*([^\n|]+)", text)
                mw = re.search(r"\|\s*bowling\s*=\s*([^\n|]+)", text)
                if not (mb or mw):
                    continue
                found += 1
                mapping[title] = (norm_hand(mb.group(1)) if mb else None,
                                  mw.group(1).strip() if mw else "")
            time.sleep(0.7)
        print(f"wiki pages with style infobox: {found}")
        for nm in names:
            if nm in rows and rows[nm]["batting_hand"]:
                continue
            for v in title_variants(nm):
                hit = mapping.get(v)
                if hit:
                    rows[nm] = {"name": nm, "batting_hand": hit[0], "bowling_style_raw": hit[1],
                                "bowling_style": norm_style(hit[1]), "source": "Wikipedia infobox",
                                "source_url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(v.replace(" ", "_"))}
                    break
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["name", "batting_hand", "bowling_style_raw", "bowling_style", "source", "source_url"])
        w.writeheader()
        for nm in sorted(rows, key=lambda s: s.lower()):
            w.writerow(rows[nm])
    known_hand = sum(1 for r in rows.values() if r["batting_hand"])
    known_bowl = sum(1 for r in rows.values() if r["bowling_style"])
    print(f"wrote {OUT}: {len(rows)} players, batting_hand known={known_hand}, bowling_style known={known_bowl}, archive coverage={len(rows)}/{len(names)}")


if __name__ == "__main__":
    main()
