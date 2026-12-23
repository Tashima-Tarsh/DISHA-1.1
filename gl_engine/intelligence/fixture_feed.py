"""Universal fixture catalog, identity reconciliation and source health."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout, wait
from datetime import datetime, timezone
import json
import csv
import io
import logging
import re
import time
import unicodedata

from botocore.exceptions import ClientError
from ..providers.espn import ESPNCricinfoClient
from ..providers.cricbuzz import CricbuzzClient
from ..providers.espn_site import ESPNSiteClient
from ..providers.cricbuzz_web import CricbuzzWebClient

KEY = "fixture-feed/v1/latest.json"
REGISTRY_KEY = "fixture-feed/v1/people.csv"
REGISTRY_URL = "https://cricsheet.org/register/people.csv"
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
    for match in sorted(matches, key=lambda x: ({"espn_public":0,"espncricinfo":1,"cricbuzz_web":2,"cricbuzz":3}.get(x.get("provider"),4), x["id"])):
        # Public provider IDs differ; merge their references only with exact team
        # labels (including gender/age suffixes), same valid instant and format.
        if match.get("provider")=="cricbuzz_web" and match.get("start_utc") and match.get("format"):
            def cross_key(m):
                return (tuple(sorted(re.sub(r"[^a-z0-9]+","",unicodedata.normalize("NFKD",t).casefold()) for t in m["teams"])),
                        _timestamp(m.get("start_utc")),m.get("format"))
            exact=[m for m in canonical if m.get("provider")=="espn_public" and cross_key(m)==cross_key(match)
                   and (not m.get("gender") or not match.get("gender") or m["gender"]==match["gender"])]
            if len(exact)==1:
                existing=exact[0]
                existing.setdefault("provider_references",[]).append({"provider":match["provider"],"provider_id":match["provider_id"],"series_id":match.get("series_id"),"source_url":match.get("source_url")})
                existing.setdefault("observations",[]).append(match)
                continue
            if len(exact)>1:
                quarantine.append({"reason":"AMBIGUOUS_CROSS_PROVIDER_FIXTURE","matches":exact+[match]})
                continue
        key = (_team_key(match["teams"][0]), _team_key(match["teams"][1]),
               match.get("start_utc"), _team_key(match.get("competition") or ""), match.get("gender"), match.get("format"))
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
    if provider == "espn_public":
        from ..providers.espn_site import normalize_event
        return normalize_event(raw["event"],raw["league"])
    if provider == "cricbuzz_web":
        from ..providers.cricbuzz_web import normalize as normalize_web
        return normalize_web(raw)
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
        raw=s3.get_object(Bucket=bucket, Key=DETAIL_KEY.format(f"{provider}-{provider_id}"))["Body"].read(4_000_001)
        if len(raw)>4_000_000:raise ValueError("Fixture detail snapshot too large")
        return json.loads(raw)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            return {"status": "NOT_POLLED", "provider": provider, "provider_id": provider_id}
        raise


def provider_registry(payload):
    """Only unique exact Cricinfo keys from the attributed Cricsheet register."""
    by_id={}
    for row in csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))):
        canonical=str(row.get("identifier") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",canonical):continue
        for field in ("key_cricinfo","key_cricinfo_2","key_cricinfo_3"):
            key=str(row.get(field) or "").strip()
            if re.fullmatch(r"\d{1,12}",key):by_id.setdefault(key,set()).add(canonical)
    return {key:next(iter(canonicals)) for key,canonicals in by_id.items() if len(canonicals)==1}


def load_provider_registry(s3,bucket):
    """Use the existing S3 cache; refresh weekly from Cricsheet's public register."""
    cached=None;fresh=False
    try:
        response=s3.get_object(Bucket=bucket,Key=REGISTRY_KEY)
        cached=response["Body"].read(4_000_001)
        if len(cached)>4_000_000:cached=None
        modified=response.get("LastModified")
        fresh=bool(modified and (datetime.now(timezone.utc)-modified).total_seconds()<7*86400)
    except (ClientError,ValueError,TypeError,KeyError):
        pass
    if cached and fresh:return provider_registry(cached)
    try:
        import requests
        response=requests.get(REGISTRY_URL,timeout=4,headers={"User-Agent":"DISHA/1.1 fixture service"})
        response.raise_for_status()
        if response.url!=REGISTRY_URL or len(response.content)>4_000_000:
            raise ValueError("Unexpected register response")
        registry=provider_registry(response.content)
        if len(registry)<1000:raise ValueError("Register missing expected exact IDs")
        try:s3.put_object(Bucket=bucket,Key=REGISTRY_KEY,Body=response.content,ContentType="text/csv",Metadata={"source-url":REGISTRY_URL},ServerSideEncryption="AES256")
        except ClientError:log.warning("Registry cache update unavailable")
        return registry
    except Exception as exc:
        log.warning("Cricsheet register refresh unavailable: %s",type(exc).__name__)
        return provider_registry(cached) if cached else {}


def _deduplicate_quarantine(entries: list[dict]) -> list[dict]:
    """Retain current and prior conflicts once, without repeated-poll growth."""
    unique = []
    seen = set()
    for entry in entries:
        marker = json.dumps(entry, sort_keys=True, allow_nan=False)
        if marker not in seen:
            seen.add(marker)
            unique.append(entry)
    return unique


def refresh(s3, bucket: str, espn=None, cricbuzz=None, detail_limit: int = 8,
            poll_deadline_seconds: float = 22.0, espn_public=None, cricbuzz_web=None) -> dict:
    if not 0 < poll_deadline_seconds <= 22:
        raise ValueError("Fixture polling budget must be positive and at most 22 seconds")
    deadline=time.monotonic()+poll_deadline_seconds
    previous=read(s3,bucket)
    health={};all_matches=[]
    # Explicitly injected legacy clients remain usable for compatibility/tests.
    # Actual production uses the two tested, keyless public website adapters.
    legacy_injected=espn is not None or cricbuzz is not None
    clients={}
    if legacy_injected:
        clients={"espncricinfo":espn or ESPNCricinfoClient(timeout=6),
                 "cricbuzz":cricbuzz or CricbuzzClient(timeout=6)}
    if not legacy_injected or espn_public is not None:
        clients["espn_public"]=espn_public or ESPNSiteClient(timeout=4)
    if not legacy_injected or cricbuzz_web is not None:
        clients["cricbuzz_web"]=cricbuzz_web or CricbuzzWebClient(timeout=5)
    executor=ThreadPoolExecutor(max_workers=len(clients)+1)
    registry_task=None
    try:
        jobs={provider:executor.submit(client.discover) for provider,client in clients.items()}
        if "espn_public" in clients:registry_task=executor.submit(load_provider_registry,s3,bucket)
        wait(jobs.values(),timeout=min(12.0,max(0.0,deadline-time.monotonic())))
        for provider,job in jobs.items():
            if not job.done():health[provider]={"status":"UNAVAILABLE","count":0,"error_type":"PollDeadlineExceeded"};continue
            try:
                items,st=job.result();all_matches.extend(items);health[provider]=st
            except Exception as exc:
                health[provider]={"status":"UNAVAILABLE","count":0,"error_type":type(exc).__name__}
        if registry_task is not None and registry_task.done():
            try:clients["espn_public"].registry=registry_task.result()
            except Exception:log.warning("Identity register unavailable")
    finally:executor.shutdown(wait=False,cancel_futures=True)
    matches,quarantine=reconcile(all_matches)
    degraded=any(v.get("status")!="OK" or v.get("series_errors") or v.get("page_errors") or v.get("invalid_events") for v in health.values())
    fresh=bool(all_matches)
    if degraded:
        # Fresh observations remain fresh even when optional discovery is incomplete.
        # Coverage and observation freshness are distinct properties.
        failed_providers={provider for provider,value in health.items()
                          if value.get("status")!="OK" or value.get("series_errors") or value.get("page_errors") or value.get("invalid_events")}
        current={m["id"] for m in all_matches}
        current_refs={(m.get("provider"),m.get("provider_id")) for m in all_matches}
        for match in matches:
            if match.get("provider") in failed_providers:
                match["source_coverage_partial"]=True
            match["stale"]=False
        matches.extend({**m,"stale":True,"verification":"CACHED_SOURCE_OBSERVATION_NOT_CURRENT"}
                       for m in previous.get("matches",[]) if m["id"] not in current
                       and m.get("provider") in failed_providers
                       and not any((ref.get("provider"),ref.get("provider_id")) in current_refs
                                   for ref in m.get("provider_references",[])))
        quarantine.extend(previous.get("quarantine",[]))
    if not all_matches and previous.get("matches") and degraded:
        # A total provider outage is not evidence that every fixture disappeared. Preserve
        # the complete prior catalog as stale; do not alternate healthy feeds with empty ones.
        matches = [{**m, "stale": True, "verification": "CACHED_SOURCE_OBSERVATION_NOT_CURRENT"}
                   for m in previous["matches"]]
    detailed=[]
    if all_matches:
        eligible=[m for m in matches if not m.get("stale") and (m["provider"]=="espn_public" or (m["provider"]=="espncricinfo" and m.get("match_slug")))]
        def priority(m):
            stamp=_timestamp(m.get("start_utc")) or float("inf")
            delta=stamp-datetime.now(timezone.utc).timestamp()
            group=0 if m["status"]=="LIVE" else 1 if m["status"]=="UPCOMING" and delta<86400 else 2 if m["status"]=="COMPLETED" and delta>-86400 else 3
            return group,not any("india" in str(t).casefold() for t in m["teams"]),abs(delta)
        eligible=sorted(eligible,key=priority)[:detail_limit]
        if eligible and time.monotonic()<deadline:
            workers=ThreadPoolExecutor(max_workers=min(4,len(eligible)))
            try:
                jobs={workers.submit(clients[m["provider"]].detail,m,include_commentary=False):m for m in eligible}
                wait(jobs,timeout=max(0.0,deadline-time.monotonic()-1))
                for future,match in jobs.items():
                    try:
                        if not future.done():raise FutureTimeout("Fixture detail deadline")
                        detail=future.result()
                        if match["provider"]=="espncricinfo":detail.update(_detail_summary(detail,match))
                        detail["status"]="SOURCE_RETRIEVED"
                        detail["provider"]=match["provider"]
                        detail["provider_id"]=match["provider_id"]
                        detailed.append(detail)
                        for key in ("squads","playing_xi","toss","info","detail_errors","format","gender","scores","xi_status"):
                            if detail.get(key) is not None:match[key]=detail[key]
                        match["detail_status"]="SOURCE_RETRIEVED"
                        match["detail_observed_at"]=detail["observed_at"]
                        s3.put_object(Bucket=bucket,Key=DETAIL_KEY.format(f"{match['provider']}-{match['provider_id']}"),
                                     Body=json.dumps(detail,allow_nan=False).encode(),ContentType="application/json",ServerSideEncryption="AES256")
                    except Exception as exc:
                        error_type = "PollDeadlineExceeded" if isinstance(exc, (FutureTimeout, TimeoutError)) else type(exc).__name__
                        log.warning("Fixture detail unavailable %s: %s",match.get("id"),error_type)
                        match["detail_status"]="DETAIL_UNAVAILABLE"
                        match["detail_errors"]={"detail":{"type":error_type}}
            finally:workers.shutdown(wait=False,cancel_futures=True)
    observed_at=utcnow()
    for match in matches:
        if match.get("detail_status")=="DETAIL_UNAVAILABLE":
            key=DETAIL_KEY.format(f"{match['provider']}-{match['provider_id']}")
            try:
                raw=s3.get_object(Bucket=bucket,Key=key)["Body"].read(4_000_001)
                if len(raw)<=4_000_000:
                    detail=json.loads(raw)
                    detail["status"]="STALE_DETAIL_NOT_CURRENT"
                    detail["current_detail_status"]="DETAIL_UNAVAILABLE"
                    detail["detail_observed_at"]=detail.get("observed_at")
                    s3.put_object(Bucket=bucket,Key=key,Body=json.dumps(detail,allow_nan=False).encode(),ContentType="application/json",ServerSideEncryption="AES256")
            except (ClientError,ValueError,TypeError,KeyError):
                pass
    snapshot={"schema":"disha.fixture-catalog.v2","matches":sorted(matches,key=lambda m:(m.get("start_utc") or "",m["id"]),reverse=True)[:500],
              "quarantine":_deduplicate_quarantine(quarantine),"sources":health,"details_retrieved":len(detailed),
              "observed_at":observed_at,"previous_observed_at":previous.get("observed_at"),
              "last_successful_observed_at":observed_at if fresh else previous.get("last_successful_observed_at") or previous.get("observed_at"),
              "stale":not fresh,"partial_outage":degraded and bool(all_matches)}
    from .historical_warehouse import quality_report
    snapshot["quality_report"]=quality_report(detailed)
    raw=json.dumps(snapshot,allow_nan=False).encode()
    if len(raw)>4_000_000:raise ValueError("Catalog exceeds storage limit")
    s3.put_object(Bucket=bucket,Key=KEY,Body=raw,ContentType="application/json",ServerSideEncryption="AES256")
    return snapshot
