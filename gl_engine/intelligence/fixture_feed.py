"""Universal fixture catalog, identity reconciliation and source health."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout, wait
from datetime import datetime, timezone
import json
import logging
import re
import time
import unicodedata

from botocore.exceptions import ClientError
from ..providers.espn import ESPNCricinfoClient
from ..providers.cricbuzz import CricbuzzClient

KEY = "fixture-feed/v1/latest.json"
DETAIL_KEY = "fixture-feed/v1/details/{}.json"
log = logging.getLogger(__name__)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _team_key(value: str) -> str:
    text = unicodedata.normalize("NFKD", value).casefold()
    text = re.sub(r"\b(women|woman|men|womens|mens|under[- ]?\d+|u\d+|women's|men's)\b", "", text)
    return re.sub(r"[^a-z0-9]+", "", text)


def _timestamp(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError):
        return None


def reconcile(matches: list[dict]) -> tuple[list[dict], list[dict]]:
    """Merge only exact identities; quarantine possible but unconfirmed duplicates."""
    canonical, quarantine, buckets = [], [], {}
    for match in sorted(matches, key=lambda x: (x.get("provider") != "espncricinfo", x["id"])):
        key = (_team_key(match["teams"][0]), _team_key(match["teams"][1]),
               match.get("start_utc"), _team_key(match.get("competition") or ""))
        if match.get("start_utc") and key in buckets:
            existing = buckets[key]
            # Same real teams, competition and instant: merge source references.
            if existing.get("status") != match.get("status") or existing.get("scores") != match.get("scores"):
                quarantine.append({"reason": "CONFLICTING_SOURCE_OBSERVATIONS", "matches": [existing, match]})
                continue
            refs = existing.setdefault("provider_references", [])
            refs.append({"provider": match["provider"], "provider_id": match["provider_id"],
                         "series_slug": match.get("series_slug"), "match_slug": match.get("match_slug")})
            for field in ("toss", "scores", "scorecard", "squads"):
                if existing.get(field) is None and match.get(field) is not None:
                    existing[field] = match[field]
            existing["observations"] = (existing.get("observations") or []) + [match]
            continue
        match["provider_references"] = [{"provider": match["provider"], "provider_id": match["provider_id"],
                                        "series_slug": match.get("series_slug"), "match_slug": match.get("match_slug")}]
        if match.get("start_utc"):
            buckets[key] = match
        canonical.append(match)
    return canonical, quarantine


def confirmed_xi(detail: dict, team_names: list[str]) -> dict | None:
    """Extract scorecard XI only when all 22 identities are confirmed by source."""
    content = (detail.get("evidence", {}).get("scorecard") or {}).get("content", {})
    innings = content.get("innings") or []
    by_team = {}
    for inning in innings:
        team = inning.get("team") or {}
        name = team.get("longName") or team.get("name")
        players = []
        for row in inning.get("inningBatsmen") or []:
            player = row.get("player") or {}
            identity = player.get("longName") or player.get("name")
            if identity:
                players.append({"id": player.get("objectId") if player.get("objectId") is not None else player.get("id"),
                                "name": identity,
                                "batting_styles": player.get("longBattingStyles"),
                                "bowling_styles": player.get("longBowlingStyles"),
                                "roles": player.get("playingRoles"),
                                "position": len(players) + 1})
        if name and len(players) == 11:
            by_team[name] = players
    # Preserve the original team order when source names match exactly.
    if len(by_team) == 2 and all(name in by_team for name in team_names):
        return {name: by_team[name] for name in team_names}
    return None


def _detail_summary(detail: dict, match: dict) -> dict:
    evidence = detail["evidence"]
    info = evidence.get("info") or {}
    scorecard = evidence.get("scorecard") or {}
    content = scorecard.get("content") or {}
    squads = content.get("matchPlayers") or None
    return {
        "scorecard": scorecard,
        "squads": squads,
        "playing_xi": confirmed_xi(detail, match["teams"]),
        "toss": (info.get("toss") or match.get("toss")),
        "info": info,
        "overs": evidence.get("overs"),
        "partnerships": evidence.get("partnerships"),
        "fall_of_wickets": evidence.get("fall_of_wickets"),
        "commentary": evidence.get("commentary"),
        "ball_by_ball": evidence.get("ball_by_ball"),
        "detail_errors": detail.get("errors") or {},
    }


def normalize(provider: str, raw: dict) -> dict:
    """Normalize authorized JSON-feed records without inferring absent evidence."""
    from ..providers.espn import ESPNCricinfoClient
    from ..providers.cricbuzz import CricbuzzClient
    if provider == "espncricinfo":
        return ESPNCricinfoClient().normalize_match(raw)
    if provider == "cricbuzz":
        return CricbuzzClient().normalize_match(raw)
    raise ValueError("Invalid source")


def read(s3, bucket: str) -> dict:
    try:
        body = s3.get_object(Bucket=bucket, Key=KEY)["Body"].read(4_000_001)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            return {"matches": [], "sources": {}, "observed_at": None, "quarantine": []}
        raise
    if len(body) > 4_000_000:
        raise ValueError("Feed snapshot too large")
    value = json.loads(body)
    if not isinstance(value, dict) or not isinstance(value.get("matches"), list):
        raise ValueError("Invalid stored fixture catalog")
    return value


def read_detail(s3, bucket: str, provider: str, provider_id: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", provider) or not re.fullmatch(r"[A-Za-z0-9_-]+", provider_id):
        raise ValueError("Invalid provider fixture identity")
    try:
        return json.loads(s3.get_object(Bucket=bucket, Key=DETAIL_KEY.format(f"{provider}-{provider_id}"))["Body"].read())
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            return {"status": "NOT_POLLED", "provider": provider, "provider_id": provider_id}
        raise


def refresh(s3, bucket: str, espn=None, cricbuzz=None, detail_limit: int = 8, poll_deadline_seconds: float = 22.0) -> dict:
    if not 0 < poll_deadline_seconds <= 22:
        raise ValueError("Fixture polling budget must be positive and at most 22 seconds")
    deadline = time.monotonic() + poll_deadline_seconds
    previous = read(s3, bucket)
    health, all_matches = {}, []
    # Provider reads must not block the Lambda past its synchronous deadline.
    # A timed-out thread performs only network reads and cannot write S3.
    espn_client = espn or ESPNCricinfoClient(timeout=6)
    cricbuzz_client = cricbuzz or CricbuzzClient(timeout=6)
    pool = ThreadPoolExecutor(max_workers=2)
    try:
        jobs = {
            "espncricinfo": pool.submit(espn_client.discover),
            "cricbuzz": pool.submit(cricbuzz_client.discover),
        }
        wait(jobs.values(), timeout=min(10.0, max(0.0, deadline-time.monotonic())))
        for provider, job in jobs.items():
            if not job.done():
                health[provider] = {"status": "UNAVAILABLE", "count": 0, "error_type": "PollDeadlineExceeded"}
                continue
            try:
                items, status = job.result()
                all_matches.extend(items)
                health[provider] = status
            except Exception as exc:
                health[provider] = {"status": "UNAVAILABLE", "count": 0, "error_type": type(exc).__name__}
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    matches, quarantine = reconcile(all_matches)
    detailed = []
    for match in sorted((x for x in matches if x["provider"] == "espncricinfo" and x.get("match_slug")),
                        key=lambda x: (x["status"] != "LIVE", x.get("start_utc") or ""))[:detail_limit]:
        if time.monotonic() >= deadline:
            log.warning("Fixture detail polling deadline reached")
            break
        try:
            worker = ThreadPoolExecutor(max_workers=1)
            try:
                task = worker.submit(espn_client.detail, match, include_commentary=match["status"] != "UPCOMING")
                detail = task.result(timeout=max(0.0, deadline-time.monotonic()))
            finally:
                worker.shutdown(wait=False, cancel_futures=True)
            detail.update(_detail_summary(detail, match))
            detailed.append(detail)
            match.update({k: detail[k] for k in ("squads", "playing_xi", "toss", "info", "detail_errors")})
            match["detail_status"] = "SOURCE_RETRIEVED" if detail.get("scorecard") else "DETAIL_UNAVAILABLE"
            match["detail_observed_at"] = detail["observed_at"]
            s3.put_object(Bucket=bucket, Key=DETAIL_KEY.format(f"{match['provider']}-{match['provider_id']}"),
                          Body=json.dumps(detail, allow_nan=False).encode(), ContentType="application/json",
                          ServerSideEncryption="AES256")
        except FutureTimeout:
            match["detail_status"] = "DETAIL_UNAVAILABLE"
            match["detail_errors"] = {"detail": {"type": "PollDeadlineExceeded"}}
            break
        except Exception as exc:
            log.warning("ESPN detail failed for %s: %s", match.get("id"), exc)
            match["detail_status"] = "DETAIL_UNAVAILABLE"
            match["detail_errors"] = {"detail": {"type": type(exc).__name__, "message": str(exc)[:300]}}
    observed_at = utcnow()
    snapshot = {
        "schema": "disha.fixture-catalog.v2",
        "matches": sorted(matches, key=lambda m: (m.get("start_utc") or "", m["id"]), reverse=True)[:500],
        "quarantine": quarantine,
        "sources": health,
        "details_retrieved": len(detailed),
        "observed_at": observed_at,
        "previous_observed_at": previous.get("observed_at"),
        "stale": False if health.get("espncricinfo", {}).get("status") == "OK" else True,
    }
    from .historical_warehouse import quality_report
    snapshot["quality_report"] = quality_report(detailed)
    raw = json.dumps(snapshot, allow_nan=False).encode()
    if len(raw) > 4_000_000:
        raise ValueError("Catalog exceeds storage limit")
    s3.put_object(Bucket=bucket, Key=KEY, Body=raw, ContentType="application/json", ServerSideEncryption="AES256")
    return snapshot

