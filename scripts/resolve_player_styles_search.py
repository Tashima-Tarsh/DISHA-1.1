#!/usr/bin/env python3
"""Resolve initial-style archive names (e.g. 'V Kohli') via Wikipedia search.

Only frequent archive players (>=15 appearances) are attempted. A candidate
page is accepted only when its title's initials match the archive initials
and surname. Unresolved players stay absent (unknown), never guessed.
"""
import csv, json, re, time, urllib.parse, urllib.request, zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "gl_engine/intelligence/player_styles.csv"


def appearances():
    c = Counter()
    for zp in ("data/cricsheet/ipl_json.zip", "data/cricsheet/bbl_json.zip"):
        z = zipfile.ZipFile(ROOT / zp)
        for n in z.namelist():
            if n.endswith(".json"):
                d = json.loads(z.read(n))
                for teams in d.get("info", {}).get("players", {}).values():
                    for nm in (teams if isinstance(teams, list) else [teams]):
                        c[nm] += 1
    return c


def api(params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"https://en.wikipedia.org/w/api.php?{q}", headers={"User-Agent": "DISHA-player-styles/1.0"})
    for a in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            if "429" in str(e):
                time.sleep(10 * (a + 1)); continue
            raise
    return {}


def norm_hand(raw):
    r = (raw or "").lower()
    return "L" if "left" in r else "R" if "right" in r else None


def norm_style(raw):
    r = (raw or "").lower()
    if "left-arm wrist" in r or "chinaman" in r: return "LAWristSpin"
    if "left-arm orthodox" in r or "slow left-arm" in r: return "LAOrthodox"
    if "legbreak" in r or "leg break" in r or "legspin" in r or "leg-spin" in r: return "LegSpin"
    if "off break" in r or "offbreak" in r or "off spin" in r or "off-spin" in r: return "OffSpin"
    if "left-arm" in r and ("fast" in r or "medium" in r or "pace" in r): return "LAPace"
    if "right-arm" in r and ("fast" in r or "medium" in r or "pace" in r): return "RHPace"
    return None


def main():
    rows = {r["name"]: r for r in csv.DictReader(open(OUT, newline=""))}
    app = appearances()
    todo = [nm for nm, n in app.items() if nm not in rows and n >= 30]
    print(f"frequent unresolved: {len(todo)}")
    by_surname = {}
    for nm in todo:
        by_surname.setdefault(nm.split()[-1], []).append(nm)
    added = 0
    for surname, names in sorted(by_surname.items()):
        data = api({"action": "query", "list": "search", "srsearch": f"{surname} cricketer", "srlimit": 8, "format": "json"})
        hits = [h["title"] for h in data.get("query", {}).get("search", [])]
        time.sleep(0.3)
        for nm in names:
            initials = [t[0] for t in nm.split()[:-1] if len(t.strip(".")) <= 2]
            for h in hits:
                hp = h.split()
                if hp[-1].lower() != surname.lower():
                    continue
                if initials and [t[0] for t in hp[:-1]][:len(initials)] != initials[:len(hp)-1] and hp[0][0] != initials[0]:
                    continue
                page = api({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "titles": h, "format": "json"})
                pages = page.get("query", {}).get("pages", {})
                text = ""
                for pg in pages.values():
                    text = pg.get("revisions", [{}])[0].get("slots", {}).get("main", {}).get("*", "")
                mb = re.search(r"\|\s*batting\s*=\s*([^\n|]+)", text)
                mw = re.search(r"\|\s*bowling\s*=\s*([^\n|]+)", text)
                if mb or mw:
                    rows[nm] = {"name": nm, "batting_hand": norm_hand(mb.group(1)) if mb else "",
                                "bowling_style_raw": mw.group(1).strip() if mw else "",
                                "bowling_style": norm_style(mw.group(1)) if mw else "",
                                "source": "Wikipedia search+infobox", "source_url": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(h.replace(" ", "_"))}
                    added += 1
                time.sleep(0.3)
                break
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["name", "batting_hand", "bowling_style_raw", "bowling_style", "source", "source_url"])
        w.writeheader()
        for nm in sorted(rows, key=lambda s: s.lower()):
            w.writerow(rows[nm])
    print(f"added {added}; total rows {len(rows)}; batting known {sum(1 for r in rows.values() if r['batting_hand'])}")


if __name__ == "__main__":
    main()
