"""ESPNcricinfo adapter built on the pinned cricdata package.

Every response preserves provider identity, discovery slugs, observation time,
and unavailable/error state separately from successful source observations.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import logging
from typing import Any, Callable

log = logging.getLogger(__name__)

FORMAT_MAP = {
    "TEST": "TEST",
    "ODI": "ODI",
    "T20": "T20",
    "T20I": "IT20",
    "T10": "T10",
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _end_time(start, end):
    if not start or not end:
        return None
    try:
        parse = lambda value: datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return end if parse(end) >= parse(start) else None
    except (ValueError, TypeError):
        return None


def _status_text(value):
    return value if isinstance(value, str) and "{{" not in value else None


def _slug(obj: dict) -> str | None:
    slug, identity = obj.get("slug"), obj.get("objectId")
    return f"{slug}-{identity}" if slug and identity is not None else None


def _team_name(entry: dict) -> str | None:
    team = entry.get("team", {})
    return team.get("longName") or team.get("name") or team.get("abbreviation")


def _value(source: dict, *names: str):
    for name in names:
        value = source.get(name)
        if value is not None:
            return value
    return None


class ESPNCricinfoClient:
    provider = "espncricinfo"
    source = "https://www.espncricinfo.com/"
    package = "cricdata==0.3.2"
    package_commit = "9cf210abdb8e73d7b4bbd6233e0de321c43ce503"

    def __init__(self, client=None, timeout: int = 20):
        self.timeout = timeout
        self._client = client

    @property
    def client(self):
        if self._client is None:
            from cricdata import CricinfoClient
            self._client = CricinfoClient(timeout=self.timeout)
        return self._client

    def health(self, status="OK", started=None, count=None, error=None) -> dict:
        return {
            "provider": self.provider,
            "url": self.source,
            "package": self.package,
            "package_commit": self.package_commit,
            "status": status,
            "count": count,
            "error_type": type(error).__name__ if error else None,
            "error": str(error)[:500] if error else None,
            "latency_ms": round(1000 * (datetime.now(timezone.utc).timestamp() - started), 1) if started is not None else None,
            "observed_at": _utcnow(),
        }

    def _discover_matches(self) -> list[dict]:
        return self.client.live_matches()

    def normalize_match(self, raw: dict) -> dict | None:
        teams = raw.get("teams") or []
        identity = raw.get("objectId") or raw.get("id")
        if not isinstance(teams, list) or len(teams) != 2 or identity is None:
            raise ValueError("Missing source identity or teams")
        if isinstance(teams[0], str):
            names = [str(x).strip() for x in teams]
            if not all(names) or names[0].casefold() == names[1].casefold():
                raise ValueError("Two actual source teams required")
            identity = str(identity)
            if raw.get("format") == "T20I":
                raw = {**raw, "format": "IT20"}
            normalized = {
                "id": f"espncricinfo:{identity}", "provider": self.provider, "provider_id": identity,
                "source": self.source, "source_url": None, "teams": names,
                "team_ids": [None, None], "start_utc": raw.get("start_utc"),
                "end_utc": _end_time(raw.get("start_utc"), raw.get("end_utc")), "status": raw.get("status") if raw.get("status") in {"UPCOMING","LIVE","COMPLETED","CANCELLED"} else "UNKNOWN",
                "stage": None, "state": None, "status_text": _status_text(raw.get("status_text")),
                "format": raw.get("format") if raw.get("format") in {"T20","IT20","ODI","T10","TEST"} else None,
                "provider_format": raw.get("format"), "gender": raw.get("gender") if raw.get("gender") in {"male","female"} else None,
                "scope": raw.get("scope"), "competition": raw.get("competition"), "venue": raw.get("venue"),
                "ground_id": None, "scores": raw.get("scores"), "toss": raw.get("toss"),
                "playing_xi": None, "squads": raw.get("squads"), "scorecard": raw.get("scorecard"),
                "series_slug": None, "match_slug": None,
                "verification": "SOURCE_REPORTED_NOT_INDEPENDENTLY_VERIFIED",
            }
            if isinstance(raw.get("toss"), dict) and raw["toss"].get("winner") in names and raw["toss"].get("decision") in {"bat","bowl"}:
                normalized["toss"] = raw["toss"]
            else:
                normalized["toss"] = None
            xi = raw.get("playing_xi")
            if isinstance(xi, dict) and set(xi) == set(names) and all(isinstance(v,list) and len(v) == 11 for v in xi.values()):
                normalized["playing_xi"] = xi
            return normalized
        names = [_team_name(t) for t in teams]
        if not all(names) or names[0].casefold() == names[1].casefold():
            return None
        series = raw.get("series") or {}
        series_slug, match_slug = _slug(series), _slug(raw)
        stage, state = str(raw.get("stage") or "").upper(), str(raw.get("state") or "").upper()
        if raw.get("isCancelled"):
            status = "CANCELLED"
        elif stage in {"FINISHED", "RESULT", "POST"} or state in {"POST", "RESULT", "FINISHED"}:
            status = "COMPLETED"
        elif stage == "RUNNING" or state == "LIVE":
            status = "LIVE"
        else:
            status = "UPCOMING"
        ground = raw.get("ground") or {}
        town = (ground.get("town") or {}).get("name")
        ground_name = ground.get("name") or ground.get("smallName")
        winner = raw.get("tossWinnerTeamId")
        choice = raw.get("tossWinnerChoice")
        toss_winner = next((names[i] for i, entry in enumerate(teams)
                            if str(entry.get("team", {}).get("id")) == str(winner)), None)
        decision = "bat" if choice == 1 else "bowl" if choice == 2 else None
        toss = {"winner": toss_winner, "decision": decision} if toss_winner and decision else None
        scores = {str(i): {"score": entry.get("score"), "score_info": entry.get("scoreInfo"),
                          "team": names[i], "team_id": entry.get("team", {}).get("id")}
                  for i, entry in enumerate(teams)}
        provider_id = str(identity)
        identity = f"espncricinfo:{provider_id}"
        return {
            "id": identity,
            "provider": self.provider,
            "provider_id": provider_id,
            "source": self.source,
            "source_url": f"https://www.espncricinfo.com/series/{match_slug}/live-cricket-score" if match_slug else None,
            "teams": names,
            "team_ids": [entry.get("team", {}).get("id") for entry in teams],
            "start_utc": raw.get("startTime") or raw.get("startDate"),
            "end_utc": _end_time(raw.get("startTime") or raw.get("startDate"), raw.get("endDate")),
            "status": status,
            "stage": stage,
            "state": state,
            "status_text": _status_text(raw.get("statusText")) or _status_text(raw.get("status")),
            "format": FORMAT_MAP.get(str(raw.get("format") or "").upper()),
            "provider_format": raw.get("format"),
            "gender": None,
            "scope": "international" if raw.get("internationalClassId") is not None else "domestic",
            "competition": series.get("longName") or series.get("name"),
            "venue": f"{ground_name}, {town}" if ground_name and town else ground_name,
            "ground_id": ground.get("objectId") or ground.get("id"),
            "scores": scores,
            "toss": toss,
            "series_slug": series_slug,
            "match_slug": match_slug,
            "playing_xi": None,
            "squads": None,
            "scorecard": None,
            "verification": "SOURCE_REPORTED_NOT_INDEPENDENTLY_VERIFIED",
        }

    def discover(self) -> tuple[list[dict], dict]:
        started = datetime.now(timezone.utc).timestamp()
        try:
            raw = self._discover_matches()
            items = [item for item in (self.normalize_match(x) for x in raw) if item]
            return items, self.health("OK", started, len(items))
        except Exception as exc:
            log.warning("ESPN discovery failed: %s", exc)
            return [], self.health("UNAVAILABLE", started, 0, exc)

    def fixtures(self, filter_name: str) -> Any:
        if filter_name not in {"current", "future", "recent"}:
            raise ValueError("filter must be current, future or recent")
        return self.client.cricket_fixtures(filter_name)

    def series_fixtures(self, series_slug: str) -> Any:
        return self.client.series_fixtures(series_slug)

    def series_matches(self, series_slug: str) -> Any:
        return self.client.series_matches(series_slug)

    def series_squads(self, series_slug: str) -> Any:
        return self.client.series_squads(series_slug)

    def match_info(self, series_slug: str, match_slug: str) -> Any:
        return self.client.match_info(series_slug, match_slug)

    def match_scorecard(self, series_slug: str, match_slug: str) -> Any:
        return self.client.match_scorecard(series_slug, match_slug)

    def match_commentary(self, series_slug: str, match_slug: str) -> Any:
        return self.client.match_commentary(series_slug, match_slug)

    def match_ball_by_ball(self, series_slug: str, match_slug: str) -> Any:
        return self.client.match_ball_by_ball(series_slug, match_slug)

    def match_overs(self, series_slug: str, match_slug: str) -> Any:
        return self.client.match_overs(series_slug, match_slug)

    def match_partnerships(self, series_slug: str, match_slug: str) -> Any:
        return self.client.match_partnerships(series_slug, match_slug)

    def match_fall_of_wickets(self, series_slug: str, match_slug: str) -> Any:
        return self.client.match_fall_of_wickets(series_slug, match_slug)

    def search_players(self, query: str) -> Any:
        return self.client.search_players(query)

    def player_bio(self, player_id: int | str) -> Any:
        return self.client.player_bio(player_id)

    def player_career_stats(self, player_id, fmt, stat_type) -> Any:
        return self.client.player_career_stats(player_id, fmt, stat_type)

    def player_innings(self, player_id, fmt, stat_type) -> Any:
        return self.client.player_innings(player_id, fmt, stat_type)

    def player_match_list(self, player_id, fmt, stat_type) -> Any:
        return self.client.player_match_list(player_id, fmt, stat_type)

    def player_ground_stats(self, player_id, fmt, stat_type) -> Any:
        return self.client.player_ground_stats(player_id, fmt, stat_type)

    def team_career_stats(self, team_id, fmt) -> Any:
        return self.client.team_career_stats(team_id, fmt)

    def team_match_list(self, team_id, fmt) -> Any:
        return self.client.team_match_list(team_id, fmt)

    def ground_stats(self, ground_id, fmt) -> Any:
        return self.client.ground_stats(ground_id, fmt)

    def detail(self, match: dict, include_commentary: bool = True) -> dict:
        """Retrieve match evidence in bounded parallel calls, retaining failures."""
        series_slug, match_slug = match.get("series_slug"), match.get("match_slug")
        if not series_slug or not match_slug:
            raise ValueError("Provider series and match slugs required")
        methods: dict[str, Callable[[], Any]] = {
            "info": lambda: self.match_info(series_slug, match_slug),
            "scorecard": lambda: self.match_scorecard(series_slug, match_slug),
            "overs": lambda: self.match_overs(series_slug, match_slug),
            "partnerships": lambda: self.match_partnerships(series_slug, match_slug),
            "fall_of_wickets": lambda: self.match_fall_of_wickets(series_slug, match_slug),
        }
        if include_commentary:
            methods["commentary"] = lambda: self.match_commentary(series_slug, match_slug)
            methods["ball_by_ball"] = lambda: self.match_ball_by_ball(series_slug, match_slug)
        evidence, errors = {}, {}
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = {name: pool.submit(fn) for name, fn in methods.items()}
            for name, future in futures.items():
                try:
                    evidence[name] = future.result(timeout=self.timeout + 5)
                except Exception as exc:
                    errors[name] = {"type": type(exc).__name__, "message": str(exc)[:300]}
        return {"provider": self.provider, "provider_id": match["provider_id"],
                "series_slug": series_slug, "match_slug": match_slug,
                "observed_at": _utcnow(), "evidence": evidence, "errors": errors}
