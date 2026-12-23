#!/usr/bin/env python3
"""Fetch bounded public ESPN cricket style facts by exact Cricsheet-linked athlete IDs."""
import argparse
import collections
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import zipfile

import requests

BASE = "https://site.web.api.espn.com/apis/common/v3/sports/cricket/athletes/"
FIELDS = ["name","batting_hand","bowling_style_raw","bowling_style","source","source_url",
          "canonical_id","provider_id","observed_at","response_sha256"]


def bowling_style(value):
    text=value.lower().replace("–","-")
    if "left-arm wrist" in text or "chinaman" in text: return "LAWristSpin"
    if "left-arm orthodox" in text or "slow left-arm" in text: return "LAOrthodox"
    if "legbreak" in text or "leg break" in text or "leg-spin" in text or "legspin" in text: return "LegSpin"
    if "offbreak" in text or "off break" in text or "off spin" in text or "off-spin" in text: return "OffSpin"
    if "left-arm" in text and any(v in text for v in ("fast","medium","pace")): return "LAPace"
    if "right-arm" in text and any(v in text for v in ("fast","medium","pace")): return "RHPace"
    return ""


def profile(raw, registered, observed_at):
    athlete=json.loads(raw)["athlete"]
    if str(athlete["id"])!=registered["key_cricinfo"] or athlete.get("type")!="cricket":
        raise ValueError("Profile identity mismatch")
    def single(key):
        facts={item["description"] for item in athlete.get(key) or [] if isinstance(item,dict) and isinstance(item.get("description"),str)}
        return next(iter(facts)) if len(facts)==1 else ""
    bat,bowl=single("batStyle"),single("bowlStyle")
    hand={"Left-hand bat":"L","Right-hand bat":"R"}.get(bat,"")
    if not hand and not bowling_style(bowl):raise ValueError("No unambiguous style facts")
    return {"name":registered["unique_name"],"batting_hand":hand,"bowling_style_raw":bowl,"bowling_style":bowling_style(bowl),
            "source":"ESPN public cricket athlete profile via Cricsheet canonical register",
            "source_url":BASE+registered["key_cricinfo"],"canonical_id":registered["identifier"],
            "provider_id":registered["key_cricinfo"],"observed_at":observed_at,"response_sha256":hashlib.sha256(raw).hexdigest()}


def select(archive, opening_limit, bowling_limit, since=None):
    opening,bowling=collections.Counter(),collections.Counter()
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not name.endswith(".json"):continue
            d=json.loads(z.read(name)); people=d["info"]["registry"]["people"]
            if since and max(d["info"]["dates"])<since:continue
            for inn in d.get("innings",[]):
                if inn.get("super_over"):continue
                try:first=inn["overs"][0]["deliveries"][0]
                except (KeyError,IndexError):continue
                opening.update(people[p] for p in (first["batter"],first["non_striker"]) if p in people)
                bowlers={row["bowler"] for over in inn.get("overs",[]) for row in over.get("deliveries",[])}
                bowling.update(people[p] for p in bowlers if p in people)
    return list(dict.fromkeys([pid for pid,_ in opening.most_common(opening_limit)]+[pid for pid,_ in bowling.most_common(bowling_limit)]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",required=True)
    parser.add_argument("--register",default="data/cricsheet/register/people.csv")
    parser.add_argument("--output",required=True)
    parser.add_argument("--opening-limit",type=int,default=25)
    parser.add_argument("--bowling-limit",type=int,default=20)
    parser.add_argument("--since",help="Select the most frequent identities on or after this match date")
    args=parser.parse_args()
    if not 0<=args.opening_limit<=30 or not 0<=args.bowling_limit<=30:parser.error("Each profile limit is 0-30")
    with open(args.register,newline="") as f: register={r["identifier"]:r for r in csv.DictReader(f)}
    output=Path(args.output); saved={}
    if output.exists():
        with output.open(newline="") as f:saved={r["canonical_id"]:r for r in csv.DictReader(f)}
    candidates=select(args.archive,args.opening_limit,args.bowling_limit,args.since)
    attempted=0
    with requests.Session() as session:
        for pid in candidates:
            if pid in saved:continue
            row=register.get(pid)
            if not row or not row.get("key_cricinfo","").isdigit():continue
            attempted+=1
            try:
                response=session.get(BASE+row["key_cricinfo"],timeout=6)
                if response.status_code in (429,403):
                    print("STOP provider refused or throttled requests",response.status_code,flush=True);break
                response.raise_for_status()
                item=profile(response.content,row,datetime.now(timezone.utc).isoformat())
                saved[pid]=item
                print("verified",row["unique_name"],item["batting_hand"],item["bowling_style"],flush=True)
            except (requests.RequestException,ValueError,KeyError) as exc:
                print("unavailable",pid,type(exc).__name__,flush=True)
            finally:time.sleep(1.1)
    with output.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS,lineterminator="\n");writer.writeheader();writer.writerows(sorted(saved.values(),key=lambda r:r["canonical_id"]))
    print("attempted",attempted,"saved",len(saved),flush=True)


if __name__=="__main__":main()
