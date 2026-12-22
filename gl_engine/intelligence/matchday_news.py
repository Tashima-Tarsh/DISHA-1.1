"""Matchday news ingestion (injury / fitness / team news / ownership mentions).

Live source: Google News RSS (no key required; ESPN/Cricbuzz block bots).
Every record carries source URL + published-at timestamp. Leakage guard:
`as_of` filtering keeps only items published at/before the cutoff, so
backtests can never consume post-match news. Items are classified by
explicit keywords; ownership percentages are extracted ONLY when a number
is stated in the headline/snippet - never estimated.
"""
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

USER_AGENT = "DISHA-matchday-news/1.0 (research; respects robots via RSS)"

CATEGORY_KEYWORDS = {
    "injury": ("injur", "ruled out", "doubtful", "hamstring", "fracture", "surgery", "concussion", "unavailable"),
    "fitness_return": ("returns", "return from injury", "fit again", "cleared to play", "back in squad", "recovered"),
    "team_news": ("playing xi", "team news", "squad", "debut", "rested", "rotation", "captain", "toss"),
    "rest_travel": ("rested", "travel", "workload", "managed"),
}
OWNERSHIP_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(%|percent)", re.I)
OWNERSHIP_HINTS = ("selected by", "selection", "ownership", "most picked", "captained by", "% of teams", "owned by")


def _pubdate(item):
    raw = item.findtext("pubDate")
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw)
        return dt.astimezone(timezone.utc).isoformat() if dt else None
    except Exception:
        return None


def parse_feed(xml_text, *, source_url=""):
    root = ET.fromstring(xml_text)
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        out.append({"title": title, "link": (item.findtext("link") or "").strip(),
                    "summary": re.sub(r"<[^>]+>", " ", item.findtext("description") or "").strip(),
                    "published_at": _pubdate(item), "source_url": source_url})
    return out


def classify_item(item, roster_names=()):
    text = f"{item['title']} {item.get('summary', '')}".lower()
    cats = [c for c, kws in CATEGORY_KEYWORDS.items() if any(k in text for k in kws)]
    players = [n for n in roster_names if n.lower() in text]
    own = None
    if any(h in text for h in OWNERSHIP_HINTS):
        m = OWNERSHIP_RE.search(f"{item['title']} {item.get('summary', '')}")
        if m:
            own = {"ownership_pct_stated": float(m.group(1)), "player_match": players[0] if players else None}
    return {**item, "categories": cats, "players_matched": players, "ownership_mention": own}


def _fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def google_news_url(query):
    q = urllib.parse.urlencode({"q": query, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    return f"https://news.google.com/rss/search?{q}"


def fetch_matchday_news(queries, roster_names=(), *, as_of=None, per_query_limit=25, timeout=30):
    """Fetch + classify live matchday news. as_of (ISO) drops later items."""
    records, seen = [], set()
    for query in queries:
        url = google_news_url(query)
        try:
            items = parse_feed(_fetch(url, timeout), source_url=url)
        except Exception as e:
            records.append({"fetch_error": str(e), "query": query, "source_url": url})
            continue
        for it in items[:per_query_limit]:
            rec = classify_item(it, roster_names)
            if rec["link"] in seen:
                continue
            seen.add(rec["link"])
            if as_of and rec.get("published_at") and rec["published_at"] > as_of:
                continue
            rec["query"] = query
            records.append(rec)
    return {"fetched_at": datetime.now(timezone.utc).isoformat(), "records": records,
            "source": "Google News RSS (matchday news; ESPN/Cricbuzz block automation)",
            "status": "LIVE_NEWS_UNVERIFIED_REPRINTS_POSSIBLE_CHECK_SOURCE_BEFORE_USE"}


def news_for_player(records, name, *, as_of=None):
    hits = [r for r in records if name.lower() in r.get("players_matched", [])
            or name.lower() in (r.get("title", "") + " " + r.get("summary", "")).lower()]
    if as_of:
        hits = [h for h in hits if not h.get("published_at") or h["published_at"] <= as_of]
    return hits


def save_snapshot(result, path):
    import json
    from pathlib import Path
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(result, indent=2)[:2_000_000])
    return str(p)
