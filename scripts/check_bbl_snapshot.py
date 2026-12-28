"""Validate a daily Cricsheet archive and inventory coverage against the shipped fit."""
import hashlib
import json
from pathlib import Path
import zipfile
from datetime import date


def inventory(path):
    matches = {}
    with zipfile.ZipFile(path) as z:
        if sum(f.file_size for f in z.infolist()) > 256 * 1024**2:
            raise ValueError("Unexpected BBL archive size")
        for name in z.namelist():
            if not name.endswith(".json"):
                continue
            key = Path(name).stem
            if not key.isdecimal() or key in matches:
                raise ValueError("Invalid or duplicate match ID")
            doc = json.loads(z.read(name))
            info = doc["info"]
            if info["event"]["name"] != "Big Bash League" or info["gender"] != "male":
                raise ValueError("Unexpected competition")
            day = date.fromisoformat(info["dates"][0])
            balls = sum(len(o["deliveries"]) for inn in doc["innings"] if not inn.get("super_over")
                        for o in inn.get("overs", []))
            matches[key] = {"day": day.isoformat(), "teams": info["teams"], "balls": balls}
    if len(matches) < 665:
        raise ValueError("BBL history incomplete")
    pending = [k for k,v in matches.items() if v["day"] > "2026-12-16" and v["balls"]]
    overlap = [k for k in pending if matches[k]["day"] == "2026-12-28" and
               set(matches[k]["teams"]) == {"Brisbane Heat", "Adelaide Strikers"}]
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), matches=matches,
                latest=max(v["day"] for v in matches.values()), after_snapshot=pending,
                reconcile_with_cricbuzz_167537_before_refit=overlap)


if __name__ == "__main__":
    import sys
    print(json.dumps(inventory(Path(sys.argv[1])),sort_keys=True))
