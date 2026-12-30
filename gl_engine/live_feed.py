"""Live Cricket Feed Adapter for ESPN Cricinfo & Cricdata SDK.
Fetches real-time live matches, scores, and match states with strict status separation:
VERIFIED_LIVE, UPCOMING, COMPLETED_RESULT, and HISTORICAL_SIMULATED.
Integrates `cricdata` (ESPNcricinfo Python SDK) for zero-key live scorecards, toss, and telemetry.
"""

import urllib.request
try:
    from defusedxml import ElementTree as ET
except ImportError:  # Optional hardened parser; preserve existing deployments.
    import xml.etree.ElementTree as ET
import json
import re
import time
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

_CACHED_MATCHES: List[Dict[str, Any]] = []
_CACHE_TIMESTAMP: float = 0.0
_CACHE_TTL_SECONDS: float = 60.0  # 1 minute cache TTL

def _fetch_from_cricdata_sdk() -> List[Dict[str, Any]]:
    """Fetches structured live matches from ESPNcricinfo via cricdata SDK without API keys."""
    try:
        from cricdata import CricinfoClient
        raw_matches = CricinfoClient().live_matches()
        if not raw_matches:
            return []

        formatted = []
        for m in raw_matches:
            teams = m.get("teams", [])
            team_home_obj = teams[0] if len(teams) > 0 else {}
            team_away_obj = teams[1] if len(teams) > 1 else {}

            home_info = team_home_obj.get("team", {})
            away_info = team_away_obj.get("team", {})

            home_name = home_info.get("longName") or home_info.get("name")
            away_name = away_info.get("longName") or away_info.get("name")

            if not m.get("objectId") or not home_name or not away_name or home_name == away_name:
                continue

            score_home = team_home_obj.get("score") or ""
            score_away = team_away_obj.get("score") or ""

            stage = (m.get("stage") or "").upper()
            state_val = (m.get("state") or "").upper()
            status_text = m.get("statusText") or m.get("status") or ""

            if stage == "RUNNING" or state_val == "LIVE":
                state = "VERIFIED_LIVE"
                status_label = "LIVE NOW"
            elif stage in ("FINISHED", "RESULT") or state_val in ("POST", "RESULT"):
                state = "COMPLETED_RESULT"
                status_label = "RESULT"
            else:
                state = "UPCOMING"
                status_label = "SCHEDULED"

            ground_info = m.get("ground", {})
            ground_name = ground_info.get("name") or ground_info.get("smallName") or ""
            ground_town = ground_info.get("town", {}).get("name") or ""
            venue_display = f"{ground_name}, {ground_town}" if ground_town else ground_name

            # Real toss extraction
            toss_winner_id = m.get("tossWinnerTeamId")
            toss_choice = m.get("tossWinnerChoice") # 1 = bat, 2 = bowl
            toss_winner = None
            toss_decision = None
            if toss_choice in (1, 2):
                if str(home_info.get("id")) == str(toss_winner_id):
                    toss_winner = home_name
                elif str(away_info.get("id")) == str(toss_winner_id):
                    toss_winner = away_name
                if toss_winner:
                    toss_decision = "bat" if toss_choice == 1 else "bowl"
            toss_str = (f"{toss_winner} won toss & elected to {toss_decision} first"
                        if toss_winner and toss_decision else None)

            series_name = m.get("series", {}).get("name") or ""
            match_title = f"{home_name} vs {away_name}"
            series_name_lower = series_name.lower()
            home_lower = home_name.lower()
            away_lower = away_name.lower()

            if "ranji" in series_name_lower:
                category = "RANJI_TROPHY"
                cat_label = series_name
            elif any(w in series_name_lower or w in home_lower or w in away_lower for w in ["women", "wmn", "eca"]):
                category = "WOMEN_CRICKET"
                cat_label = "Women's Cricket"
            elif any(w in series_name_lower for w in ["tri-series", "in south africa", "in australia", "in india", "world cup", "championship", "test", "odi"]):
                category = "INTERNATIONAL"
                cat_label = "International Cricket"
            else:
                category = "DOMESTIC_LEAGUES"
                cat_label = "Domestic League"

            formatted.append({
                "id": f"cricdata_{m['objectId']}",
                "match_date": m.get("startDate") or m.get("date"),
                "category": category,
                "category_label": cat_label,
                "series_name": series_name,
                "title": match_title,
                "team_home": home_name,
                "team_away": away_name,
                "score_home": score_home,
                "score_away": score_away,
                "state": state,
                "status": status_label,
                "provider": "cricdata (ESPNcricinfo SDK)",
                "data_provenance": "LIVE_CRICDATA_SDK",
                "details": f"{series_name} • {status_text}",
                "link": f"https://www.espncricinfo.com/series/{m.get('series', {}).get('slug', 'cricket')}/{m.get('slug', 'match')}-{m.get('objectId', '')}/live-cricket-score",
                "pitch_report": None,
                "toss": toss_str,
                "toss_winner": toss_winner,
                "toss_decision": toss_decision,
                "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                "venue": venue_display,
                "format": m.get("format")
            })
        return formatted
    except Exception as e:
        print(f"[LiveFeed] cricdata SDK query note: {e}")
        return []

_LIVE_MATCH_DETAILS_CACHE: Dict[str, Dict[str, Any]] = {}
_LIVE_MATCH_DETAILS_TIMES: Dict[str, float] = {}

def load_cricdata_match_detail(match_id: str) -> Optional[Dict[str, Any]]:
    """Detail adapter unavailable until sourced venue measurements and XI can be separated.

    A scorecard cannot establish pitch soil, weather, official fantasy credits,
    ownership or win probability. Live discovery remains independently available.
    """
    return None


def _fetch_from_espn_rss() -> List[Dict[str, Any]]:
    """Fallback XML parser for ESPN Cricinfo live RSS feed."""
    url = "https://static.cricinfo.com/rss/livescores.xml"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    matches = []
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=5) as response:
            xml_data = response.read()
            root = ET.fromstring(xml_data)

            for item in root.findall(".//item"):
                title = item.find("title").text if item.find("title") is not None else ""
                description = item.find("description").text if item.find("description") is not None else ""
                link = item.find("link").text if item.find("link") is not None else ""

                if not title:
                    continue

                teams_split = re.split(r"\s+v\s+", title, flags=re.IGNORECASE)
                team_home = teams_split[0].strip() if len(teams_split) > 0 else ""
                team_away = teams_split[1].strip() if len(teams_split) > 1 else ""

                is_active_live = "*" in title or "live" in description.lower() or "in progress" in description.lower()
                is_won = "won" in description.lower() or "won" in title.lower()

                if is_active_live:
                    state = "VERIFIED_LIVE"
                    status_label = "LIVE NOW"
                elif is_won:
                    state = "COMPLETED_RESULT"
                    status_label = "RESULT"
                else:
                    state = "UPCOMING"
                    status_label = "SCHEDULED"

                clean_home = re.sub(r"[\d/\*]|(?:\(.*?\))", "", team_home).strip()
                clean_away = re.sub(r"[\d/\*]|(?:\(.*?\))", "", team_away).strip()

                # Detect dynamic rain reduction in match feed (e.g. "reduced to 13 overs per side", "10 ov match")
                curtailed_overs = None
                rain_search = re.search(r"(?:reduced|curtailed|revised)\s+(?:to\s+)?(\d+)\s*overs?", f"{description} {title}", re.IGNORECASE)
                if not rain_search:
                    rain_search = re.search(r"(\d+)\s*overs?\s*(?:per\s*side|match|shootout)", f"{description} {title}", re.IGNORECASE)
                if rain_search:
                    try:
                        parsed_ov = int(rain_search.group(1))
                        if parsed_ov > 0:
                            curtailed_overs = parsed_ov
                    except ValueError as exc:
                        import logging
                        logging.getLogger(__name__).debug("Invalid curtailed overs text: %s", exc)

                if not link or not clean_home or not clean_away or clean_home == clean_away:
                    continue
                import hashlib
                matches.append({
                    "id": "espn_rss_" + hashlib.sha256(link.encode()).hexdigest(),
                    "title": title.replace("*", "").strip(),
                    "team_home": clean_home or "Team A",
                    "team_away": clean_away or "Team B",
                    "score_home": "",
                    "score_away": "",
                    "state": state,
                    "status": status_label,
                    "curtailed_overs": curtailed_overs,
                    "is_rain_affected": curtailed_overs is not None,
                    "provider": "ESPN Cricinfo RSS",
                    "data_provenance": "ESPN_RSS_REFERENCE_UNVERIFIED",
                    "details": description,
                    "link": link,
                    "pitch_report": None,
                    "toss": None,
                    "toss_winner": None,
                    "toss_decision": None,
                    "observed_at_utc": datetime.now(timezone.utc).isoformat()
                })
    except Exception as e:
        print(f"[LiveFeed] ESPN live RSS note: {e}")
    return matches

def fetch_espn_cricinfo_live_matches(force_refresh: bool = False) -> List[Dict[str, Any]]:
    """Return measured SDK observations without substituting another provider.

    ESPN RSS has its own explicitly-labelled retrieval function. Its records
    cannot be returned as ESPNcricinfo SDK data after an SDK failure.
    """
    global _CACHED_MATCHES, _CACHE_TIMESTAMP
    now = time.monotonic()
    if not force_refresh and _CACHED_MATCHES and (now - _CACHE_TIMESTAMP < _CACHE_TTL_SECONDS):
        return _CACHED_MATCHES

    try:
        matches = _fetch_from_cricdata_sdk()
    except Exception as exc:
        print(f"[LiveFeed] ESPN SDK retrieval failed: {exc}")
        matches = []
    # RSS is a separate provider path, never a substitute SDK observation.
    _CACHED_MATCHES = matches
    _CACHE_TIMESTAMP = now
    return matches

def get_fixture_toss_feed(match_id: Optional[str] = None) -> Dict[str, Any]:
    """Only actual source metadata for the requested saved fixture.

    This is a manual-user-attested feed until independent source verification
    succeeds. No hard-coded fixtures, weather, commentary, captains or delays.
    """
    if not isinstance(match_id, str) or not match_id.strip():
        raise ValueError("Explicit connected match_id required")
    from .match_catalog import get_match_data
    doc = get_match_data(match_id)
    meta = doc["match_info"]
    toss = meta.get("toss") or {}
    venue = meta.get("venue") or {}
    winner = toss.get("winner")
    decision = toss.get("choice")
    return {
        "status": meta.get("status", "USER_SUPPLIED_UNVERIFIED"),
        "data_provenance": "USER_SUPPLIED_UNVERIFIED",
        "match_id": match_id,
        "match_name": meta.get("name"),
        "format": meta.get("format"),
        "venue": venue.get("name"),
        "is_toss_done": bool(winner and decision),
        "toss_winner": winner,
        "toss_choice": decision,
        "toss_statement": toss.get("statement"),
        "pitch_nature": venue.get("pitch_nature"),
        "avg_first_innings": venue.get("avg_first_innings"),
        "avg_second_innings": venue.get("avg_second_innings"),
        "captains": {},
        "rain_probability_pct": None,
        "weather_condition": None,
        "temperature_f": None,
        "ground_condition": None,
        "overs_curtailed": None,
        "projected_overs": None,
        "cutoff_time_ist": None,
        "latest_commentary": None,
        "last_updated": None,
    }


def get_ind_wi_live_toss_feed(match_id: Optional[str] = None) -> Dict[str, Any]:
    """Legacy call alias. Returns only requested fixture data, never legacy match fixtures."""
    return get_fixture_toss_feed(match_id)
