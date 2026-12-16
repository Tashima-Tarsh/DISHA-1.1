"""Source-attributed cricket news discovery, without inferred playing XI or toss."""
import html
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote

import requests


SUBSCRIPTION_NEWS = {
    "gnews": ("GNEWS_API_KEY", "https://gnews.io/"),
    "newsdata": ("NEWSDATA_API_KEY", "https://newsdata.io/docs"),
    "currents": ("CURRENTS_API_KEY", "https://currentsapi.services/"),
    "mediastack": ("MEDIASTACK_API_KEY", "https://mediastack.com/"),
    "guardian": ("GUARDIAN_API_KEY", "https://open-platform.theguardian.com/"),
}


def unavailable_news_sources():
    return {name: {"status": "AUTHORIZATION_REQUIRED",
                   "required_environment": environment, "source": source}
            for name, (environment, source) in SUBSCRIPTION_NEWS.items()
            if not os.environ.get(environment)}


def search_wikipedia(query, *, limit=5, before=None, session=None, timeout=15):
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 160:
        raise ValueError("News query must be 2-160 characters")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("News result limit must be 1-20")
    cutoff = datetime.fromisoformat(before.replace("Z", "+00:00")) if before else None
    if cutoff is not None and cutoff.tzinfo is None:
        raise ValueError("News cutoff must include timezone")
    response = (session or requests).get("https://en.wikipedia.org/w/api.php", params={
        "action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": limit},
        headers={"User-Agent": "DISHA-Research/1.1"}, timeout=timeout)
    response.raise_for_status()
    document = response.json()
    results = document.get("query", {}).get("search")
    if not isinstance(results, list):
        raise ValueError("Invalid Wikipedia search response")
    records = []
    for row in results:
        if not isinstance(row.get("title"), str) or not row.get("pageid"):
            continue
        modified = row.get("timestamp")
        if cutoff is not None and modified and datetime.fromisoformat(modified.replace("Z", "+00:00")) >= cutoff:
            continue
        title = row["title"]
        records.append({"provider": "wikipedia", "title": title,
                        "url": "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_")),
                        "source_modified_utc": modified,
                        "snippet": html.unescape(re.sub(r"<[^>]+>", "", row.get("snippet", ""))),
                        "confirmation": "UNCONFIRMED_BACKGROUND_RESEARCH",
                        "playing_xi_verified": False, "toss_verified": False,
                        "availability_verified": False})
    return {"status": "WORKING_VERIFIED", "provider": "wikipedia", "count": len(records),
            "records": records, "before": before,
            "source": "https://www.mediawiki.org/wiki/API:Main_page",
            "subscription_sources": unavailable_news_sources(),
            "does_not_establish_official_team_news": True}
