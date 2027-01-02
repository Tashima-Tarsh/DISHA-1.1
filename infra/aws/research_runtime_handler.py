"""Authenticated research API. Existing trained artifacts only; no live-XI claims."""
import base64
import datetime
import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path
import boto3
from botocore.exceptions import ClientError

from gl_engine.intelligence.pipeline import Fixture, analyze_fixture
from gl_engine.intelligence.runtime_routes import route_from_event
from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import load_evidence
from gl_engine.evidence_scoring import score_evidence
from gl_engine.intelligence.actual_result import actual_result_report
from gl_engine.intelligence import research_records, match_workspace, conditional_report, fixture_feed, research_execution, bbl_research, model_inventory, full_match_research, fixture_snapshots
from gl_engine.intelligence.lineup_research import optimize
from gl_engine.intelligence.prediction_skills import summary as prediction_skill_summary

S3=boto3.client("s3")
BUCKET=os.environ["DATA_BUCKET"]
DIGEST=os.environ["ARCHIVE_SHA"]
PREFIXES={model:os.environ[model.upper()+"_MODEL_PREFIX"] if model.upper()+"_MODEL_PREFIX" in os.environ else os.environ.get(model.split("_")[0].upper()+"_MODEL_PREFIX", "") for model in ("male_T20","female_T20","male_ODI","female_ODI")}
EXPECTED="DELIVERY_RESEARCH_ARTIFACT_VALIDATED_NOT_FULL_FANTASY_CERTIFICATION"

def response(status,data):
    return {"statusCode":status,"headers":{"Content-Type":"application/json","Cache-Control":"no-store"},"body":json.dumps(data,allow_nan=False)}

def manifest(gender, match_format="T20"):
    if match_format == "IT20": match_format = "T20"
    if not os.environ.get("MODEL_INVENTORY_KEY"):
        prefix=PREFIXES[model_inventory.cohort(gender,match_format)]
        key=prefix+"/manifest.json"
        listing=S3.list_objects_v2(Bucket=BUCKET,Prefix=key,MaxKeys=1)
        if not any(obj["Key"]==key for obj in listing.get("Contents",[])):return None
        record=json.loads(S3.get_object(Bucket=BUCKET,Key=key)["Body"].read())
        if (record.get("status")!=EXPECTED or record.get("source_sha256")!=DIGEST or record.get("code_revision")!=prefix.split("/")[3]
            or record.get("model",{}).get("gender")!=gender or record.get("evidence",{}).get("gender")!=gender
            or record.get("model",{}).get("format")!=match_format):
            raise RuntimeError("Model artifact provenance mismatch")
        for artifact in ("model.json","evidence.json"):S3.head_object(Bucket=BUCKET,Key=prefix+"/"+artifact)
        return record
    """Resolve the exact evaluated cohort, never a gender-only T20 fallback."""
    try:
        return model_inventory.resolve_prefix(S3, BUCKET,
            os.environ.get("MODEL_INVENTORY_KEY", "models/v1/"+DIGEST+"/evaluated-inventory.json"),
            gender=gender, match_format=match_format, source_sha256=DIGEST).manifest
    except KeyError:
        return None


def binding(gender, match_format):
    # Resolve the registry once; IT20 uses the T20 delivery format.
    if match_format == "IT20": match_format = "T20"
    key = model_inventory.cohort(gender, match_format)
    if os.environ.get("MODEL_INVENTORY_KEY"):
        try:
            resolved = model_inventory.resolve_prefix(S3, BUCKET, os.environ["MODEL_INVENTORY_KEY"],
                gender=gender, match_format=match_format, source_sha256=DIGEST)
        except KeyError as exc:
            raise ValueError("Verified model manifest unavailable for requested cohort") from exc
        return resolved.cohort, resolved.prefix, resolved.manifest
    record = manifest(gender, match_format)
    if record is None:
        raise ValueError("Verified model manifest unavailable for requested cohort")
    return key, PREFIXES[key], record

def _calibration_targets(s3, bucket):
    key=os.environ.get("BBL_CALIBRATION_KEY", "gl_research/bbl/calibration/v1/phase-targets.json")
    artifact=json.loads(s3.get_object(Bucket=bucket,Key=key)["Body"].read())
    from gl_engine.intelligence.full_match_calibration import phase_targets_from_artifact
    return phase_targets_from_artifact(artifact)


def _bbl_scorecard(match):
    """Use the preserved source scorecard, not an aggregate-only match index."""
    if "innings" not in match or not match["innings"]:
        raise ValueError("Raw BBL scorecard innings unavailable")
    registry={pid:pid for team in match["teams"] for pid in match["squads"][team]}
    return {"match_id":match["match_id"],"info":{"match_id":match["match_id"],"dates":[match["date"]],"match_type":"T20","gender":"male","overs":20,"balls_per_over":6,"venue":match["venue"],"teams":match["teams"],"players":{team:match["squads"][team] for team in match["teams"]},"registry":{"people":registry},"toss":match["toss"],"outcome":match["outcome"]},"innings":match["innings"]}


def parse_body(event):
    body=event.get("body")
    if not isinstance(body,str): raise ValueError("JSON request body required")
    if len(body)>100000: raise ValueError("Request body too large")
    if event.get("isBase64Encoded"): body=base64.b64decode(body,validate=True).decode()
    def invalid(v): raise ValueError("Nonfinite JSON numbers are not allowed")
    def finite_float(v):
        value = float(v)
        if not math.isfinite(value):
            return invalid(v)
        return value
    obj=json.loads(body,parse_constant=invalid,parse_float=finite_float)
    if not isinstance(obj,dict): raise ValueError("JSON object required")
    return obj


CALIBRATION_RECEIPT_KEY = "calibration/v1/contest-calibration-receipt.json"
MIN_QUALIFYING_CONTESTS = 10  # historical receipt eligibility, NOT independent prospective certification
_CALIBRATION_CACHE = {}
_CALIBRATION_TTL_SEC = 60.0


def _calibration_receipt(s3, bucket):
    import time
    cache_key = (id(s3), bucket, CALIBRATION_RECEIPT_KEY)
    now = time.monotonic()
    hit = _CALIBRATION_CACHE.get(cache_key)
    if hit is not None and (now - hit[0]) < _CALIBRATION_TTL_SEC:
        return dict(hit[1])
    result = {
        "full_fantasy_calibrated": False,
        "actual_calibration_established": False,
        "player_sim_walkforward_calibrated": False,
        "historical_field_model_calibrated": False,
        "prospective_rank_certified": False,
        "prospective_prelock_pairs": 0,
        "prospective_reconciliation_reported": False,
        "prospective_rank_probability_calibrated": False,
    }
    try:
        raw = s3.get_object(Bucket=bucket, Key=CALIBRATION_RECEIPT_KEY)["Body"].read(1_000_001)
        data = json.loads(raw)
        if isinstance(data, dict) and data.get("contract_version") in ("v1.1", "v1.2") and int(data.get("qualifying_contests", 0)) >= MIN_QUALIFYING_CONTESTS:
            # A paired forecast and result demonstrate reconciliation, not calibrated
            # prospective probabilities. The current receipts are self-reported;
            # generated contest probabilities remain explicitly uncalibrated.
            reconciled = (data.get("prospective_reconciliation_reported") is True
                          or data.get("prospective_rank_certified") is True)
            prospective_ok = (
                data.get("prospective_rank_certified") is True
                and data.get("prospective_rank_probability_calibrated") is True
                and int(data.get("prospective_prelock_pairs", 0) or 0) >= MIN_QUALIFYING_CONTESTS
            )
            actual_ok = bool(data.get("actual_calibration_established"))
            result = {
                "full_fantasy_calibrated": bool(data.get("full_fantasy_calibrated")) and prospective_ok,
                "actual_calibration_established": actual_ok,
                "player_sim_walkforward_calibrated": bool(data.get("player_sim_walkforward_calibrated", False)),
                "historical_field_model_calibrated": bool(data.get("historical_field_model_calibrated", actual_ok)),
                "prospective_rank_certified": prospective_ok,
                "prospective_prelock_pairs": int(data.get("prospective_prelock_pairs", 0) or 0),
                "prospective_reconciliation_reported": reconciled,
                "prospective_rank_probability_calibrated": prospective_ok,
            }
    except Exception as exc:
        print(json.dumps({"warn": "calibration_receipt_read_failed", "bucket": bucket, "error_type": type(exc).__name__}))
    _CALIBRATION_CACHE[cache_key] = (now, dict(result))
    return result

def readiness(event):
    """Authenticated service readiness; never equates artifact presence with qualification."""
    if event.get("httpMethod") != "GET":
        return response(405, {"error": "Method not allowed"})
    owner = research_records.owner_from_event(event)
    try:
        models = {}
        for cohort in PREFIXES:
            gender, match_format = cohort.rsplit("_", 1)
            try:
                record = manifest(gender, match_format)
                models[cohort] = {"available": record is not None,
                                  "status": "RESEARCH_ARTIFACT_VALIDATED_NOT_FULL_FANTASY_CERTIFICATION" if record else "MODEL_MANIFEST_NOT_AVAILABLE"}
            except Exception as exc:
                models[cohort] = {"available": False, "status": "ARTIFACT_CHECK_FAILED", "error_type": type(exc).__name__}
        available = all(item["available"] for item in models.values())
        specialist_status = {}
        if (event.get("queryStringParameters") or {}).get("specialists") == "1":
            from gl_engine.intelligence.specialist_runtime import health
            specialist_status["specialist_worker"] = health(S3)
        from gl_engine.intelligence.cvc_portfolio_guard import hero11_contest_models_summary
        from gl_engine.intelligence.opponent_rank_calibration import summary as opponent_rank_summary
        from gl_engine.intelligence.scientific_verification import hero11_evidence
        cal = _calibration_receipt(S3, BUCKET)
        return response(200 if available else 503, {
                              "status": "GRAND_LEAGUE_ENGINE_READY" if available else "DEPENDENCIES_NOT_READY",
                              "scientific_certification_required": False,
                              "matchday_modes": {"pre_toss_preparation_requires_confirmed_xi": False,
                                                  "final_lineup_requires_confirmed_participants_and_toss": True},
                              "rank_objective": {"primary": "RANK_ONE", "secondary": "TOP_FIVE", "guaranteed": False},
                              "performance_evidence_status": "CALIBRATED" if cal["full_fantasy_calibrated"] else ("HISTORICAL_CALIBRATED_PROSPECTIVE_PENDING" if (cal["player_sim_walkforward_calibrated"] or cal["historical_field_model_calibrated"]) else "UNCALIBRATED"),
                              "t20_scenario_context": {"endpoint": "t20/scenario", "mode": "AUXILIARY_RESEARCH_NOT_PLAYER_SIMULATOR"},
                              "t20_bayes_quantum": {"endpoint": "t20/bayes-quantum", "mode": "PUBLIC_STATELESS_RESEARCH_ONLY", "actual_rank_calibrated": cal["actual_calibration_established"]},
                              "contest_rank_calibration": {"endpoint": "contest/rank-calibration", "actual_calibration_established": cal["actual_calibration_established"],
                                                           "receipt_scope": "HISTORICAL_ARTIFACT_RECEIPT",
                                                           "prospective_validation": "REQUIRES_RECONCILED_FROZEN_FORECAST_COHORT",
                                                           "minimum_distinct_matches": MIN_QUALIFYING_CONTESTS},
                              "service": "research-runtime", "owner_authenticated": owner is not None and owner != research_records.PUBLIC_OWNER,
                              "model_artifacts": models,
                              "qualified_production_model": cal["full_fantasy_calibrated"] and cal["actual_calibration_established"],
                              "live_xi_verified": False,
                              "full_fantasy_calibrated": cal["full_fantasy_calibrated"],
                              "player_sim_walkforward_calibrated": cal["player_sim_walkforward_calibrated"],
                              "historical_field_model_calibrated": cal["historical_field_model_calibrated"],
                              "prospective_rank_certified": cal["prospective_rank_certified"],
                              "prospective_prelock_pairs": cal["prospective_prelock_pairs"],
                              "prospective_reconciliation_reported": cal["prospective_reconciliation_reported"],
                              "prospective_rank_probability_calibrated": cal["prospective_rank_probability_calibrated"],
                              "scientific_evidence": hero11_evidence(),
                              "simulation_engine": "AVAILABLE_WHEN_MATCH_INPUTS_VALID",
                              "optimization": "AVAILABLE_WHEN_MATCH_INPUTS_VALID",
                              "post_match_learning": "PERFORMANCE_TRACKING",
                              "hero11_contest_models": hero11_contest_models_summary(), "full_opponent_rank_calibration": opponent_rank_summary(), "prediction_skills": prediction_skill_summary(), **specialist_status})
    except Exception as exc:
        print(json.dumps({"readiness_error": type(exc).__name__}))
        return response(503, {"status": "NOT_READY", "error": "Research runtime readiness check failed"})


def evidence_prefix():
    """Use the reviewed, immutable binding bundled in the accepted runtime."""
    configured = os.environ.get("FAISS_EVIDENCE_PREFIX")
    binding_path = Path(__file__).with_name("evidence_index_binding.json")
    if not binding_path.is_file():
        return configured
    binding = json.loads(binding_path.read_text(encoding="utf-8"))
    prefix = binding.get("prefix", "")
    if (not re.fullmatch(r"rag/v1/bbl-players/[0-9a-f]{64}", prefix)
            or binding.get("document_count") != 540):
        raise ValueError("Invalid packaged RAG binding")
    if configured and configured != prefix:
        raise ValueError("Lambda environment conflicts with accepted RAG binding")
    return prefix


_FAISS_STORE_CACHE = {}


def faiss_store(s3, bucket, prefix, *, expanded=False):
    """Reuse a verified artifact per warm Lambda with an explicit embedding backend."""
    if prefix not in _FAISS_STORE_CACHE:
        from botocore.config import Config
        from gl_engine.intelligence.faiss_rag import BedrockTitanEmbedder, S3FaissArtifactLoader
        if expanded:
            from gl_engine.intelligence.faiss_rag import LocalSentenceTransformerEmbedder
            embedder = LocalSentenceTransformerEmbedder(cache_folder=os.environ.get("EMBEDDING_CACHE_DIR", "/tmp/disha-embeddings"))
            expected_count = None
        else:
            timeouts = Config(connect_timeout=1, read_timeout=3, retries={"max_attempts":0})
            embedder = BedrockTitanEmbedder(boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "ap-southeast-2"), config=timeouts),
                                            max_attempts=2, sleep=lambda _:None)
            source_sha = prefix.rsplit("/",1)[-1]
            if not re.fullmatch(r"[0-9a-f]{64}",source_sha):
                raise ValueError("RAG prefix must bind an immutable source manifest checksum")
            expected_count = 540
        _FAISS_STORE_CACHE[prefix] = S3FaissArtifactLoader(
            s3,bucket,prefix,expected_document_count=expected_count).load(embedder=embedder)
    return _FAISS_STORE_CACHE[prefix]


def _calibration_file(root, name, spec, *, require_source=False, target=None):
    if not isinstance(spec, dict):
        raise ValueError("Calibration artifact reference required")
    required = {"s3_uri", "sha256"} | ({"source_sha256"} if require_source else set()) | ({"target"} if target else set())
    if set(spec) != required:
        raise ValueError("Exact calibration artifact reference fields required")
    if target is not None and spec["target"] != target:
        raise ValueError("Calibration artifact target mismatch")
    match = re.fullmatch(r"s3://([^/]+)/(.+)", spec["s3_uri"])
    if match is None:
        raise ValueError("Calibration artifact must be an S3 URI")
    bucket, key = match.groups()
    if bucket not in {BUCKET, os.environ.get("RESEARCH_DATA_BUCKET", "disha11-cricket-data-prod")}:
        raise ValueError("Calibration artifact bucket not allowed")
    if len(key) > 1024 or not key:
        raise ValueError("Invalid calibration artifact key")
    if not re.fullmatch(r"[0-9a-f]{64}", spec["sha256"]):
        raise ValueError("Calibration artifact SHA-256 required")
    if require_source and not re.fullmatch(r"[0-9a-f]{64}", spec["source_sha256"]):
        raise ValueError("Calibration source report SHA-256 required")
    data = S3.get_object(Bucket=bucket, Key=key)["Body"].read()
    if hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError("Calibration artifact digest mismatch")
    path = root / name
    path.write_bytes(data)
    return path, spec["sha256"], spec.get("source_sha256")


def handler(event,context):
    if event.get("source")=="aws.events" and event.get("detail-type")=="Scheduled Event":
        remaining = context.get_remaining_time_in_millis() / 1000 if context and hasattr(context, "get_remaining_time_in_millis") else 28
        budget = min(22.0, remaining - 4.0)
        if budget <= 0:
            return {"status": "SKIPPED_INSUFFICIENT_POLL_BUDGET"}
        snapshot=fixture_feed.refresh(S3,BUCKET,poll_deadline_seconds=budget)
        from gl_engine.intelligence.polling import metrics
        metric=metrics(snapshot,event)
        print(json.dumps(metric,allow_nan=False))
        result={"sources":snapshot["sources"],"count":len(snapshot["matches"]),"details":snapshot.get("details_retrieved",0)}
        if metric["dead_letter_required"]:
            try:
                S3.put_object(Bucket=BUCKET,Key="fixture-feed/v1/dead-letter/"+datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+".json",Body=json.dumps(metric,allow_nan=False).encode(),ContentType="application/json",ServerSideEncryption="AES256")
            except Exception as exc: print(json.dumps({"dead_letter_error":type(exc).__name__}))
        return result
    path=route_from_event(event)
    method=event.get("httpMethod")
    try:
        owner=research_records.owner_from_event(event)
        public = owner is None
        if public and path in {"fixtures", "bbl", "records", "record", "models", "readiness", "bbl/matchday", "bbl/forecast", "bbl/analyze", "matchday", "lineup", "score", "actual-result", "analyze", "t20/scenario", "prediction-skills/registry", "fixture-snapshot", "ownership/estimation-status", "evidence/query"}:
            owner = research_records.PUBLIC_OWNER
        if path=="fixture-snapshot" and method=="POST":
            return response(200, fixture_snapshots.save_fixture(S3, BUCKET, owner, parse_body(event)))
        if path=="readiness":
            return readiness(event)
        if path=="ownership/estimation-status" and method=="GET":
            from gl_engine.ownership_status import ownership_estimation_status
            return response(200, ownership_estimation_status())
        if path=="fantasy/evidence-readiness" and method=="POST":
            if owner in (None,research_records.PUBLIC_OWNER):
                return response(403,{"error":"Authenticated identity required for evidence readiness"})
            from gl_engine.intelligence.evidence_readiness_report import readiness as evidence_readiness
            return response(200,evidence_readiness(parse_body(event)))
        if path=="fantasy/evidence" and method=="POST":
            if owner in (None,research_records.PUBLIC_OWNER):
                return response(403,{"error":"Authenticated identity required for fantasy evidence"})
            from gl_engine.intelligence.evidence_ingestion_aws import save_evidence
            return response(200,save_evidence(S3,parse_body(event),bucket=BUCKET))
        if path=="prediction-skills/registry" and method=="GET":
            return response(200, prediction_skill_summary())
        if path=="evidence/query" and method=="POST":
            request=parse_body(event)
            if set(request)-{"question","player_id","limit","include_source_history","cohort","before"} or not isinstance(request.get("question"),str) or not 1<=len(request["question"].strip())<=1000:
                raise ValueError("A bounded evidence question and optional player_id/limit required")
            if "limit" in request and (type(request["limit"]) is not int or not 1<=request["limit"]<=20):
                raise ValueError("Evidence result limit must be 1-20")
            if "player_id" in request and (not isinstance(request["player_id"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",request["player_id"])):
                raise ValueError("Invalid canonical player ID")
            if "include_source_history" in request and type(request["include_source_history"]) is not bool:
                raise ValueError("include_source_history must be a Boolean")
            if "cohort" in request and request["cohort"] not in {"all-t20-male","all-t20-female","all-odi-male","all-odi-female"}:
                raise ValueError("Unknown expanded evidence cohort")
            prefix=evidence_prefix()
            if request.get("cohort") and not (os.environ.get("EXPANDED_RAG_WORKER_URL") or os.environ.get("EXPANDED_RAG_BUCKET")):
                return response(503,{"status":"EXPANDED_EVIDENCE_INDEX_NOT_CONFIGURED","documents":[],"citations":[],"llm_used":False})
            if not prefix:
                return response(503,{"status":"EVIDENCE_INDEX_NOT_CONFIGURED","documents":[],"citations":[],"llm_used":False})
            if request.get("cohort"):
                from gl_engine.intelligence.expanded_rag_runtime import query_expanded
                result=query_expanded(request["question"],player_id=request.get("player_id"),cohort=request["cohort"],before=request.get("before"),limit=request.get("limit",5))
            else:
                store=faiss_store(S3,BUCKET,prefix)
                result=store.query(request["question"],player_id=request.get("player_id"),limit=request.get("limit",5))
            from gl_engine.intelligence.faiss_rag import deterministic_answer
            if request.get("include_source_history"):
                result["source_history"]=bbl_research.expand_retrieved_evidence(
                    S3,os.environ.get("BBL_EVIDENCE_BUCKET",BUCKET),
                    os.environ.get("BBL_EVIDENCE_KEY","gl_research/bbl/cricsheet/7f3754ce9d82f94d/derived-v2/evidence.json"),
                    result["documents"])
            return response(200,{**result,"answer":deterministic_answer(result),"guardrails":"Observed evidence only; no prediction, guaranteed outcome or current-XI claim"})
        if path=="model-candidates" and method=="GET":
            from gl_engine.intelligence.matchday_candidates import catalog
            from gl_engine.intelligence.specialist_runtime import health
            return response(200,{**catalog(),"specialist_worker":health(S3)})
        if path=="research/methods" and method=="POST":
            from gl_engine.intelligence import matchday_research_methods as methods
            obj=parse_body(event)
            if obj.get("research_only") is not True:
                raise ValueError("Explicit research_only=true required")
            method_name=obj.get("method")
            params={k:v for k,v in obj.items() if k not in ("method","research_only")}
            if method_name=="dirichlet" and set(params)=={"counts","alpha"}:
                return response(200,methods.dirichlet_posterior(**params))
            if method_name=="importance_sampling" and set(params)=={"indicators","likelihood_ratios"}:
                return response(200,methods.importance_sampling(**params))
            if method_name=="chase_mdp" and set(params)=={"actions","balls_remaining","runs_required","wickets_remaining","free_hit","objective"}:
                return response(200,methods.chase_mdp(**params))
            if method_name=="weather" and set(params)=={"request"}:
                return response(200,methods.weather(params["request"]))
            if method_name=="joint_proper_scores" and set(params)=={"samples","observed"}:
                from gl_engine.intelligence.joint_statistics import multivariate_proper_scores
                return response(200,{"research_only":True,**multivariate_proper_scores(**params)})
            raise ValueError("Unknown research method or incorrect explicit inputs")
        if path=="t20/scenario" and method=="POST":
            from gl_engine.intelligence.t20_scenario_context import evaluate
            obj=parse_body(event)
            if set(obj)!={"gender","match_date","league","venue","states","research_only"} or obj.pop("research_only") is not True:
                raise ValueError("Exact explicit scenario states and research_only=true required")
            return response(200,evaluate(S3,**obj))
        if path=="t20/bayes-quantum":
            from gl_engine.intelligence import t20_bayes_quantum
            if method=="GET":
                return response(200,t20_bayes_quantum.evidence())
            if method=="POST":
                return response(200,t20_bayes_quantum.evaluate(parse_body(event)))
            return response(405,{"error":"Method not allowed"})
        if path=="contest/rank-calibration" and method=="POST":
            if owner in (None,research_records.PUBLIC_OWNER):
                return response(403,{"error":"Authenticated admin identity required for saved contest calibration"})
            obj=parse_body(event)
            if set(obj)=={"snapshots"}:
                if not isinstance(obj["snapshots"],list) or not 1<=len(obj["snapshots"])<=1000:
                    raise ValueError("Provide 1-1000 calibration snapshots")
                from gl_engine.intelligence.hidden_gems import calibrate_contest_v1_1
                cal=calibrate_contest_v1_1(obj["snapshots"])
                # Snapshot coverage alone cannot certify observed contest ranks.
                return response(200,cal)
            from gl_engine.intelligence.contest_cohort_calibration import aggregate
            if set(obj)!={"result_record_ids"} or not isinstance(obj["result_record_ids"],list) or len(obj["result_record_ids"])>1000:
                raise ValueError("Provide up to 1000 saved result record IDs")
            ids=obj["result_record_ids"]
            if any(not isinstance(v,str) or not re.fullmatch(r"[0-9a-f]{32}",v) for v in ids) or len(set(ids))!=len(ids):
                raise ValueError("Unique saved result record IDs required")
            return response(200,aggregate([research_records.load(S3,BUCKET,owner,rid) for rid in ids]))
        if path=="simulation/jobs" and method=="POST":
            if owner in (None,research_records.PUBLIC_OWNER):
                return response(403,{"error":"Authenticated admin identity required for simulation jobs"})
            obj=parse_body(event)
            from gl_engine.intelligence.worker_api import submit_job
            obj["model"]={"inventory_key":os.environ["MODEL_INVENTORY_KEY"],"source_sha256":DIGEST,
                          "prefix":obj["model"]["prefix"],"manifest_sha256":obj["model"]["manifest_sha256"]}
            result=submit_job(S3,bucket=BUCKET,owner=owner,queue=boto3.client("sqs"),
                              queue_url=os.environ["SIMULATION_QUEUE_URL"],request=obj)
            return response(202,result)
        if path=="simulation/jobs" and method=="GET":
            if owner in (None,research_records.PUBLIC_OWNER):
                return response(403,{"error":"Authenticated admin identity required for simulation jobs"})
            from gl_engine.intelligence.worker_api import job_status
            params=event.get("queryStringParameters") or {}
            if not re.fullmatch(r"[0-9a-f]{32}",params.get("id", "")):
                raise ValueError("Valid simulation job ID required")
            return response(200,job_status(S3,bucket=BUCKET,owner=owner,job_id=params["id"]))
        if path=="fixtures" and method=="GET":
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            params=event.get("queryStringParameters") or {}
            if params.get("provider") and params.get("provider_id"):
                return response(200,fixture_feed.read_detail(S3,BUCKET,params["provider"],params["provider_id"]))
            return response(200,fixture_feed.read(S3,BUCKET))
        if path=="bbl" and method=="GET":
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            params=event.get("queryStringParameters") or {}
            try:
                return response(200,bbl_research.read(S3,os.environ.get("BBL_EVIDENCE_BUCKET", BUCKET),
                    os.environ.get("BBL_EVIDENCE_KEY", "gl_research/bbl/cricsheet/7f3754ce9d82f94d/derived-v2/evidence.json"),
                    player_id=params.get("player_id"),venue=params.get("venue"),match_id=params.get("match_id")))
            except KeyError as exc:
                return response(404,{"error":str(exc.args[0])})
        if path=="bbl/matchday" and method=="POST":
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            from gl_engine.intelligence.bbl_matchday import execute
            obj=parse_body(event)
            result=execute(S3,obj)
            if obj.get("save",False):
                result["storage"]=research_records.save(S3,BUCKET,owner,"analysis",result["match_id"],obj,result)
            return response(200,result)
        if path=="bbl/forecast" and method=="POST":
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            from gl_engine.intelligence.bbl_live_research import execute
            obj=parse_body(event)
            result=execute(S3,obj)
            if obj.get("save",False):
                result["storage"]=research_records.save(S3,BUCKET,owner,"analysis",result["match_id"],obj,result)
            return response(200,result)
        if path=="bbl/analyze" and method=="POST":
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            obj=parse_body(event)
            if set(obj)-{"match_id","simulations","seed","research_only"} or obj.get("research_only") is not True:
                raise ValueError("Explicit research_only=true required")
            n=obj["simulations"]
            if type(n) is not int or not 2<=n<=50 or type(obj["seed"]) is not int or not 0<=obj["seed"]<2**32:
                raise ValueError("Invalid BBL simulation count or seed")
            match_id=obj["match_id"]
            if not re.fullmatch(r"[0-9]{6,10}", match_id):raise ValueError("Historical BBL match ID required")
            bbl_bucket=os.environ.get("BBL_EVIDENCE_BUCKET", BUCKET)
            bbl_key=os.environ.get("BBL_EVIDENCE_KEY", "gl_research/bbl/cricsheet/7f3754ce9d82f94d/derived-v2/evidence.json")
            match=bbl_research.read(S3,bbl_bucket,bbl_key,match_id=match_id)["match"]
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                prefix=os.environ["BBL_MODEL_PREFIX"]
                S3.download_file(BUCKET,prefix+"/model.json",str(root/"male.json"))
                S3.download_file(BUCKET,prefix+"/evidence.json",str(root/"male-evidence.json"))
                model=load_model(root/"male.json")
                evidence=load_evidence(root/"male-evidence.json")
                # Historical XI/toss is source-listed, not independent live-XI verification.
                import zipfile, io
                archive_bytes=S3.get_object(Bucket=bbl_bucket,Key=os.environ["BBL_RAW_KEY"])["Body"].read()
                with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
                    document=json.loads(archive.read(match_id+".json"))
                document["match_id"]=match_id
                result=full_match_research.evaluate_fixture(document,model=model,identity_evidence=evidence,n_sims=n,seed=obj["seed"],calibration=_calibration_targets(S3,bbl_bucket))
            result["match_id"]=match_id
            result["analysis_id"]=match_id
            result["n_sims"]=n
            result["saved_at"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
            result["player_ids"]=list(result["prediction"]["players"])
            result["players"]=[{"id":pid,"name":pid,"side":stats["side"],"mean":stats["mean"],"variance":stats["variance"],"quantiles":stats["quantiles"]} for pid,stats in result["prediction"]["players"].items()]
            result["covariance"]=result["prediction"].get("covariance",[])
            _cal=_calibration_receipt(S3,BUCKET)
            result.update(research_only=True,live_xi_verified=False,full_fantasy_calibrated=_cal["full_fantasy_calibrated"],actual_calibration_established=_cal["actual_calibration_established"],
                          model_artifact_prefix=prefix, model_chronology="MODEL_CUTOFF_PREMATCH_REQUIRED",
                          source_sha256=DIGEST,calibration_status="RESEARCH_CANDIDATE_NOT_CERTIFIED",
                          historical_xi_evidence="SOURCE_LISTED_NOT_INDEPENDENTLY_CONFIRMED")
            result["storage"]=research_records.save(S3,BUCKET,owner,"analysis",match_id,obj,result)
            return response(200,result)
        if path=="research" and method=="POST":
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            try:
                request=parse_body(event)
                if not isinstance(request,dict) or set(request)-{"fixture","forecast_cutoff","match_date","sources","model_key","evidence_key","n_sims","seed"}:
                    raise ValueError("Unexpected research inputs")
                result=research_execution.execute_research(S3,os.environ.get("RESEARCH_DATA_BUCKET", "disha11-cricket-data-prod"),request,owner)
                result["source_sha256"]=DIGEST
                result["storage"]=research_records.save(S3,BUCKET,owner,"analysis",result["fixture"],request,result)
                return response(200,result)
            except ValueError as exc:
                return response(422,{"error":str(exc)})
        if path=="workspace" and method in ("GET","POST"):
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            try:
                if method=="GET":
                    params=event.get("queryStringParameters") or {}
                    if params.get("list")=="1":
                        return response(200,match_workspace.list_workspaces(S3,BUCKET,owner,params.get("token")))
                    slot=params.get("slot")
                    workspace=match_workspace.get_workspace(S3,BUCKET,owner,slot)
                    return response(200,{**workspace,"pre_toss":conditional_report.read(S3,BUCKET,owner,slot,workspace.get("draft"))})
                obj=parse_body(event)
                if set(obj)!={"slot","draft","etag","analysis_id"}: raise ValueError("Exact workspace inputs required")
                return response(200,match_workspace.save_workspace(S3,BUCKET,owner,**obj))
            except ClientError as exc:
                if exc.response.get("Error",{}).get("Code") in ("PreconditionFailed","412","ConditionalRequestConflict","409"):
                    return response(409,{"error":"Workspace changed; reload before saving"})
                if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404"):
                    return response(404,{"error":"Referenced record not found"})
                raise
        if method=="GET" and path in ("records","record"):
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            params=event.get("queryStringParameters") or {}
            if path=="records":return response(200,research_records.list_records(S3,BUCKET,owner,params.get("token")))
            try:return response(200,research_records.load(S3,BUCKET,owner,params.get("id")))
            except ClientError as exc:
                if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404","AccessDenied"):return response(404,{"error":"Record not found"})
                raise
        if method=="POST" and path=="contest-field-upload":
            if owner is None or owner == research_records.PUBLIC_OWNER:
                return response(403,{"error":"Authenticated admin identity required for private contest fields"})
            from gl_engine.intelligence.contest_field import upload_ticket
            # Presigning must be SigV4, otherwise legacy S3 signing does not
            # bind all conditional-write and content-length request headers.
            from botocore.config import Config
            signer=boto3.client("s3",region_name=os.environ.get("AWS_REGION","ap-southeast-2"),
                                config=Config(signature_version="s3v4"))
            return response(200,upload_ticket(signer,BUCKET,owner,parse_body(event)))
        if method=="POST" and path=="lineup":
            if owner is None: return response(403,{"error":"Authenticated admin identity required"})
            obj=parse_body(event)
            joint=obj.get("mode")=="GL_JOINT"
            expected={"analysis_id","pool","rules","mode"} if joint else {"analysis_id","pool","rules","mode","ownership_weight"}
            # Optional ranked-portfolio controls (non-joint only): Top-N teams
            # with bounded overlap. Absent = single lineup (legacy behaviour).
            optional = {"allow_missing_ownership","objective","include_hidden_gems","portfolio_spots","target_winning_score"} if joint else {"num_teams","max_overlap"}
            if set(obj)-expected-optional-({"contest_field","contest_field_ref","contest_simulation","contest_lock_at","contest_id"} if joint else set()) or not expected<=set(obj):
                raise ValueError("Exact lineup inputs required")
            if joint:
                if "allow_missing_ownership" in obj and type(obj["allow_missing_ownership"]) is not bool:
                    raise ValueError("Ownership policy must be boolean")
                if "objective" in obj and obj["objective"] not in ("sole_first","shared_first","top_5","top_10","top_100","top_003_percent"):
                    raise ValueError("Unknown modeled rank objective")
            if not joint:
                # Cheap contract validation before storage/network access.
                if type(obj.get("num_teams", 1)) is not int or not 1 <= obj.get("num_teams", 1) <= 5:
                    raise ValueError("num_teams must be an integer in 1..5")
                if type(obj.get("max_overlap", 8)) is not int or not 0 <= obj.get("max_overlap", 8) <= 10:
                    raise ValueError("max_overlap must be an integer in 0..10")
            try:record=research_records.load(S3,BUCKET,owner,obj["analysis_id"])
            except ClientError as exc:
                if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404","AccessDenied"):return response(404,{"error":"Analysis record not found"})
                raise
            if record["kind"]!="analysis": raise ValueError("Saved match analysis required")
            from gl_engine.intelligence.evidence_binding import bind_analysis
            if "fixture" in obj or "rules" in obj:
                # A changed match/contest contract must not silently reuse an
                # older saved analysis; the caller can run a fresh prediction.
                if "fixture" in obj:
                    raise ValueError("Saved analysis requires a fresh analysis_id after fixture changes")
            if sum(k in obj for k in ("contest_field","contest_field_ref","contest_simulation"))>1:
                raise ValueError("Use one observed or generated contest field mode")
            if "contest_simulation" in obj:
                from gl_engine.intelligence.generated_contest import config as validate_generated
                validate_generated(obj["contest_simulation"])
                day=obj["contest_simulation"].get("hero11_match_date")
                if day and day != record["report"].get("match_date"):
                    raise ValueError("Hero11 date must match saved analysis")
            if "contest_id" in obj:
                from gl_engine.intelligence.contest_outcome import timestamp
                sim = obj.get("contest_simulation", {})
                if (not isinstance(obj["contest_id"], str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",obj["contest_id"])
                        or not sim.get("hero11_match_date") or sim["spots"] <= 10 or obj.get("objective") != "top_10"
                        or timestamp(obj.get("contest_lock_at")) <= datetime.datetime.now(datetime.timezone.utc)):
                    raise ValueError("Enter a Hero11 contest ID, future lock, fixture date and top ten objective with over ten spots")
            field=obj.get("contest_field")
            if "contest_field_ref" in obj:
                if owner == research_records.PUBLIC_OWNER:
                    return response(403,{"error":"Authenticated admin identity required for referenced contest fields"})
                from gl_engine.intelligence.contest_field import read_field
                try:
                    field=read_field(S3,BUCKET,owner,obj["contest_field_ref"])
                except ClientError as exc:
                    if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404","AccessDenied"):
                        return response(404,{"error":"Contest field not found"})
                    raise
            has_field="contest_field" in obj or "contest_field_ref" in obj
            if has_field and "recorded_at" not in record:
                raise ValueError("Timestamped saved forecast required for rank estimation")
            if joint:
                from gl_engine.intelligence.bbl_gl_joint import optimize_joint,optimize_matchday
                report=record["report"]
                bbl=report.get("status")=="BBL_UNIFIED_RESEARCH_NOT_CERTIFIED"
                if bbl:
                    n=report.get("n_sims");ids=report.get("player_ids",[])
                    audited=report.get("audited_innings",report.get("simulation",{}).get("audited_innings"))
                    if (report.get("research_only") is not True or report.get("format","T20")!="T20"
                            or type(n) is not int or n<24 or audited!=2*n
                            or not 22<=len(ids)<=24 or len(set(ids))!=len(ids)):
                        raise ValueError("Ledger-audited 22-24 participant BBL joint analysis required")
                    from gl_engine.intelligence.bbl_matchday import contest_credit_policy
                    roster=report.get("players")
                    pool=obj["pool"]
                    if not isinstance(roster,list) or len(roster)!=len(ids) or any(not isinstance(p,dict) for p in roster):
                        raise ValueError("Saved BBL participant roster required")
                    by={p.get("id"):p for p in roster}
                    if set(by)!=set(ids) or not isinstance(pool,list) or len(pool)!=len(ids) or any(not isinstance(p,dict) for p in pool):
                        raise ValueError("BBL platform pool must match saved participant IDs")
                    if {p.get("id") for p in pool}!=set(ids) or any(p.get("side")!=by[p["id"]].get("side") or p.get("role")!=by[p["id"]].get("role") for p in pool):
                        raise ValueError("Pool side or role contradicts BBL analysis evidence")
                    result=optimize_joint(report.get("joint_samples"),ids,pool,obj["rules"],bbl=True,credit_policy=contest_credit_policy(obj["rules"]),contest_simulation=obj.get("contest_simulation"),allow_missing_ownership=obj.get("allow_missing_ownership",False),objective=obj.get("objective","sole_first"),scenario_intelligence=report.get("scenario_intelligence"),include_hidden_gems=obj.get("include_hidden_gems",False),portfolio_spots=obj.get("portfolio_spots"),target_winning_score=obj.get("target_winning_score"))
                    result.update(format="T20",competition="Big Bash League",match_id=report.get("match_id"),audited_innings=audited)
                else:
                    result=optimize_matchday(report,report.get("joint_samples"),{"pool":obj["pool"],"rules":obj["rules"]},contest_simulation=obj.get("contest_simulation"),allow_missing_ownership=obj.get("allow_missing_ownership",False),objective=obj.get("objective","sole_first"),include_hidden_gems=obj.get("include_hidden_gems",False),portfolio_spots=obj.get("portfolio_spots"),target_winning_score=obj.get("target_winning_score"))
                if has_field:
                    from gl_engine.intelligence.contest_rank import estimate_rank
                    if not isinstance(field,dict) or not {"entries","observed_at","source"}<=set(field) or set(field)-{"entries","observed_at","source","expected_entries"}:
                        raise ValueError("Exact timestamped contest-field evidence required")
                    if not {"captain_multiplier","vice_multiplier"} <= set(obj["rules"]):
                        raise ValueError("Explicit sourced C/VC multipliers required for rank evidence")
                    # Evaluate only the untouched scenario audit block, never
                    # the proposal or selection samples used to choose the XI.
                    draws=report["joint_samples"]
                    audit_draws=draws[2*(len(draws)//3):]
                    rank=estimate_rank(audit_draws,report["player_ids"],field["entries"],
                        minimum_scenarios=8,pool=obj["pool"],platform_rules=obj["rules"],
                        captain_multiplier=obj["rules"]["captain_multiplier"],vice_multiplier=obj["rules"]["vice_multiplier"],
                        forecast_cutoff=record["recorded_at"],field_observed_at=field["observed_at"],source=field["source"],expected_entries=field.get("expected_entries"))
                    target=[entry for entry in field["entries"] if entry["mine"]]
                    if len(target)!=1:
                        raise ValueError("Exactly one target entry required")
                    chosen={p["id"]:p for p in result["players"]}
                    if (set(target[0]["player_ids"])!=set(chosen)
                            or target[0]["captain_id"]!=result["captain"]
                            or target[0]["vice_captain_id"]!=result["vice_captain"]):
                        raise ValueError("Rank target entry must match the returned lineup and C/VC")

                    rank["scenario_partition"]="AUDIT_ONLY"
                    result["rank_estimate"]=rank
                    result["rank_probability"]=rank["sole_rank_one_probability"] if field.get("expected_entries") is not None else None
                    result["contest_field_status"]="CONDITIONAL_EMPIRICAL_NOT_HISTORICALLY_CALIBRATED"
                    from gl_engine.intelligence.contest_outcome import entry_ids_digest
                    field_evidence={"observed_at":field["observed_at"],"source":field["source"],
                        "target_entry_id":target[0]["entry_id"],
                        "entry_ids_sha256":entry_ids_digest(entry["entry_id"] for entry in field["entries"]),
                        "opponent_entry_count":len(field["entries"])-1,
                        "sha256":obj["contest_field_ref"]["sha256"] if "contest_field_ref" in obj else hashlib.sha256(json.dumps(field,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()}
            else:
                result=optimize(record["report"],obj["pool"],obj["rules"],obj["mode"],obj["ownership_weight"],num_teams=obj.get("num_teams",1),max_overlap=obj.get("max_overlap",8))
            result["match_id"]=record["match_id"]
            result["analysis_id"]=obj["analysis_id"]
            _cal=_calibration_receipt(S3,BUCKET)
            result.update(research_only=True,live_xi_verified=False,full_fantasy_calibrated=_cal["full_fantasy_calibrated"],actual_calibration_established=_cal["actual_calibration_established"],
                          contest_field_status=result.get("contest_field_status","UNCALIBRATED"),source_sha256=DIGEST)
            result["result_partitions"]={
                "observed": bool(has_field and result.get("rank_estimate") or result.get("actual_rank") is not None),
                "synthetic": "contest_simulation" in obj,
                "unvalidated": True,
                "synthetic_not_real_contest_evidence": "contest_simulation" in obj,
                "observed_contest_calibration_established": False,
            }
            persisted={k:v for k,v in obj.items() if k!="contest_field"}
            if has_field:
                persisted["contest_field_evidence"]=field_evidence
            result["storage"]=research_records.save(S3,BUCKET,owner,"team",record["match_id"],persisted,result,forecast_id=obj["analysis_id"])
            if joint and (has_field or "contest_simulation" in obj):
                from gl_engine.intelligence.contest_probability import forecast_artifact
                lock_at = (field.get("contest_lock_at") or field.get("lock_at") or obj.get("contest_lock_at")) if has_field else obj.get("contest_lock_at")
                if lock_at is None:
                    # Legacy callers retain their saved team/rank estimate. New
                    # probability artifacts require an explicit contest lock.
                    return response(200, result)
                mode = "OBSERVED_CONTEST_FIELD" if has_field else "MODELED_CONTEST"
                expected_entries = (field.get("expected_entries") if has_field else obj["contest_simulation"]["spots"])
                saved_team = {"kind": "team", "record_id": result["storage"]["record_id"],
                              "recorded_at": result["storage"]["recorded_at"], "forecast_id": obj["analysis_id"],
                              "match_id": record["match_id"], "report": result, "request": persisted}
                forecast = forecast_artifact(saved_team, record, mode=mode, contest_lock_at=lock_at, expected_entries=expected_entries)
                result["probability_forecast"] = forecast
                result["forecast_storage"] = research_records.save(S3,BUCKET,owner,"forecast",record["match_id"],obj,forecast,forecast_id=result["storage"]["record_id"])
            return response(200,result)
        if method=="GET" and path in {"explainability","pca","drift","calibration"}:
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            from gl_engine.intelligence.diagnostics import load_artifact, latest_artifact
            bucket=os.environ.get("RESEARCH_DATA_BUCKET", BUCKET)
            key=(event.get("queryStringParameters") or {}).get("key")
            return response(200,latest_artifact(S3,bucket,path) if key is None else load_artifact(S3,bucket,key,path))
        if method=="GET" and path=="provider-fixtures":
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            params=event.get("queryStringParameters") or {}
            if not params.get("date"):
                raise ValueError("Explicit fixture date required")
            from gl_engine.providers.sportscore import SportScoreAdapter
            return response(200,SportScoreAdapter().fixtures(day=params["date"],limit=50))
        if path=="ask" and method=="POST":
            if owner is None:return response(403,{"error":"Authenticated admin identity required for private records"})
            request=parse_body(event)
            if set(request)-{"question"}:
                raise ValueError("Only question is supported")
            from gl_engine.intelligence.research_analyst import ResearchAnalyst
            from gl_engine.intelligence.diagnostics import latest_artifact
            analyst=ResearchAnalyst(diagnostics_loader=lambda kind:latest_artifact(S3,os.environ.get("RESEARCH_DATA_BUCKET", BUCKET),kind))
            return response(200,analyst.ask(request["question"]))
        if method=="GET" and path=="models":
            records={}
            for cohort in PREFIXES:
                gender, match_format = cohort.rsplit("_", 1)
                m=manifest(gender, match_format)
                records[cohort]={"available":False,"status":"MODEL_MANIFEST_NOT_AVAILABLE"} if m is None else {"available":True,**m}
            _cal=_calibration_receipt(S3,BUCKET)
            return response(200,{"status":"RESEARCH_MODELS","models":records,"live_xi_verified":False,"full_fantasy_calibrated":_cal["full_fantasy_calibrated"],"actual_calibration_established":_cal["actual_calibration_established"]})
        if method=="POST" and path=="score":
            obj=parse_body(event)
            expected={"match_format","role","appearance","stats","dismissed","evidence_source"}
            if set(obj)-expected-{"platform","scoring_source","scoring_version"}: raise ValueError("Exact scoring evidence fields required")
            try:
                return response(200,score_evidence(**obj))
            except NotImplementedError as exc:
                return response(501,{"error":str(exc),"platform_scoring_status":"NOT_IMPLEMENTED_SEPARATE_PROFILE_REQUIRED"})
        if method=="POST" and path=="actual-result":
            obj=parse_body(event)
            if "team_record_id" in obj:
                if owner in (None,research_records.PUBLIC_OWNER):
                    return response(403,{"error":"Authenticated admin identity required for saved-team reconciliation"})
                if set(obj) not in ({"team_record_id","evidence"},{"team_record_id","evidence_ref"}):
                    raise ValueError("Saved team ID and inline or referenced final contest evidence required")
                from gl_engine.intelligence.contest_outcome import reconcile
                try:
                    team=research_records.load(S3,BUCKET,owner,obj["team_record_id"])
                    if team.get("kind")!="team" or not team.get("forecast_id"):
                        raise ValueError("Saved GL team required")
                    analysis=research_records.load(S3,BUCKET,owner,team["forecast_id"])
                    if "evidence_ref" in obj:
                        from gl_engine.intelligence.contest_field import read_field
                        evidence=read_field(S3,BUCKET,owner,obj["evidence_ref"])
                    else:
                        evidence=obj["evidence"]
                except ClientError as exc:
                    if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404","AccessDenied"):
                        return response(404,{"error":"Saved team, analysis or contest evidence not found"})
                    raise
                result=reconcile(team,analysis,evidence)
                # Preserve legacy reconciliation when no qualifying stored
                # probability forecast exists. A new forecast is bound only to
                # the lineup-time request lock, never to a new result-time lock.
                from gl_engine.intelligence.contest_probability import supports_forecast
                mode = "OBSERVED_CONTEST_FIELD" if team["request"].get("contest_field_evidence") else "MODELED_CONTEST"
                if (team["request"].get("contest_lock_at")
                        and result["calibration"]["status"] != "UNAVAILABLE_NO_MATCHING_FROZEN_FIELD_PREDICTION"
                        and supports_forecast(team, mode)):
                    from gl_engine.intelligence.contest_probability import evaluate_forecast, forecast_artifact
                    if team["request"]["contest_lock_at"] != evidence["contest_lock_at"]:
                        raise ValueError("Completed contest lock does not match lineup-time lock")
                    forecast = forecast_artifact(team, analysis, mode=mode,
                                                 contest_lock_at=team["request"]["contest_lock_at"],
                                                 expected_entries=evidence["expected_entries"])
                    result["probability_evaluation"] = evaluate_forecast(
                        forecast, result_at=evidence["result_at"], result_source=evidence["result_source"],
                        target_entry_id=evidence["target_entry_id"], entries=evidence["entries"],
                        contest_lock_at=team["request"]["contest_lock_at"])
                    result["evaluation_storage"] = research_records.save(
                        S3, BUCKET, owner, "evaluation", evidence["match_id"], obj,
                        result["probability_evaluation"], forecast_id=obj["team_record_id"])
                summary={"team_record_id":obj["team_record_id"],"result_evidence_sha256":result["result_evidence_sha256"]}
                from gl_engine.intelligence.contest_field import store_evidence
                summary["evidence_ref"]=obj["evidence_ref"] if "evidence_ref" in obj else store_evidence(S3,BUCKET,owner,evidence)
                result["evidence_ref"]=summary["evidence_ref"]
                result["storage"]=research_records.save(S3,BUCKET,owner,"result",result["match_id"],summary,result,forecast_id=team["record_id"])
                return response(200,result)
            expected={"match_id","forecast_cutoff","result_at","result_source","entry_id","expected_participants","entries"}
            if set(obj)-{"forecast_id"}!=expected: raise ValueError("Exact supplied result fields required")
            original=dict(obj)
            forecast_id=obj.pop("forecast_id",None)
            if forecast_id is not None:
                if owner is None:return response(403,{"error":"Authenticated admin identity required for linked records"})
                try:forecast=research_records.load(S3,BUCKET,owner,forecast_id)
                except ClientError as exc:
                    if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404","AccessDenied"):return response(404,{"error":"Forecast record not found"})
                    raise
                if forecast["kind"]!="analysis" or forecast["match_id"]!=obj["match_id"] or forecast["recorded_at"]!=obj["forecast_cutoff"]:
                    raise ValueError("Result must match the stored analysis identity and recorded timestamp")
            result=actual_result_report(**obj)
            result["linked_analysis_record_id"]=forecast_id
            result["pre_match_timing_independently_verified"]=False
            if owner is not None:result["storage"]=research_records.save(S3,BUCKET,owner,"result",obj["match_id"],original,result,forecast_id=forecast_id)
            return response(200,result)
        if method=="POST" and path in ("analyze","matchday"):
            obj=parse_body(event)
            matchday=path=="matchday"
            extra={"competition","experimental_phase_adjustment","experimental_competition_context",
                   "fantasy_shrinkage","player_dispersion","match_calibration","scenario_context",
                   "tactical_state","weather_context","research_specialists"} if matchday else set()
            if set(obj)-({"fixture","simulations","seed","research_only","allow_population_prior","thresholds","lower_thresholds","model_candidate"}|extra) or obj.get("research_only") is not True:
                raise ValueError("Explicit research_only=true and fixture required")
            n=obj.get("simulations",25);seed=obj.get("seed",42)
            if type(n) is not int or not 2<=n<=50 or type(seed) is not int or not 0<=seed<2**32:
                raise ValueError("Research API permits 2-50 simulations and a 32-bit integer seed")
            f=Fixture.model_validate(obj.get("fixture"))
            if matchday:
                if not isinstance(obj.get("competition"),str) or not obj["competition"].strip():
                    raise ValueError("Explicit competition required")
                if not all(p.role is not None for p in f.team_a+f.team_b):
                    raise ValueError("Explicit sourced player roles required")
                if any(type(obj.get(k,False)) is not bool for k in ("experimental_phase_adjustment","experimental_competition_context")):
                    raise ValueError("Experimental flags must be boolean")
            context_result=None
            if matchday and "scenario_context" in obj:
                if f.format not in ("T20","IT20"):
                    raise ValueError("T20 scenario context is not valid for other formats")
                spec=obj["scenario_context"]
                if not isinstance(spec,dict) or set(spec)!={"league","states"}:
                    raise ValueError("Exact scenario_context league and states required")
                from gl_engine.intelligence.t20_scenario_context import evaluate
                context_result=evaluate(S3,gender=f.gender,match_date=f.match_date.isoformat(),
                    league=spec["league"],venue=f.venue or "unknown",states=spec["states"])
            candidate=obj.get("model_candidate")
            if "model_candidate" in obj and not isinstance(candidate,str):
                raise ValueError("Explicit registered model_candidate ID required")
            standalone=candidate.split(":",1)[1] if isinstance(candidate,str) and candidate.startswith("specialist:") else None
            if standalone is not None and standalone not in {"mlp","gru","transformer","graph","xgboost","lightgbm","catboost"}:
                raise ValueError("Unknown standalone specialist")
            ensemble_requested=candidate=="ensemble" or standalone is not None
            auto_requested=candidate=="auto"
            if ensemble_requested and (not matchday or owner in (None,research_records.PUBLIC_OWNER)):
                return response(403,{"error":"Authenticated matchday session required for specialist ensemble"})
            if auto_requested or ensemble_requested:
                from gl_engine.intelligence.matchday_candidates import automatic
                candidate=automatic(f.gender,f.format,obj.get("competition"),f.match_date)
            if matchday and type(obj.get("research_specialists",candidate is not None)) is not bool:
                raise ValueError("research_specialists must be boolean")
            candidate_result=None
            if candidate is None:
                cohort,prefix,m=binding(f.gender,f.format)
                if m is None: return response(409,{"error":"Verified model manifest unavailable"})
                if f.match_date<=datetime.date.fromisoformat(m["model"]["as_of"]):
                    raise ValueError("Fixture date must follow model evaluation cutoff")
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                stem=f.gender if f.format in ("T20","IT20") else f"{f.gender}-{f.format}"
                if candidate is not None:
                    from gl_engine.intelligence.matchday_candidates import materialize
                    candidate_result=materialize(S3,candidate,fixture=f,competition=obj.get("competition"),directory=root)
                else:
                    S3.download_file(BUCKET,prefix+"/model.json",str(root/f"{stem}.json"))
                    S3.download_file(BUCKET,prefix+"/evidence.json",str(root/f"{stem}-evidence.json"))
                    model=load_model(root/f"{stem}.json")
                    evidence=load_evidence(root/f"{stem}-evidence.json", registry_path="/var/task/people.csv") if os.path.exists("/var/task/people.csv") else load_evidence(root/f"{stem}-evidence.json")
                    if model.artifact["archive_sha256"]!=m["model"]["archive_sha256"] or evidence.data["archive_sha256"]!=m["evidence"]["archive_sha256"]:
                        raise RuntimeError("Artifact manifest mismatch")
                kwargs={}
                if matchday:
                    kwargs.update(include_samples=True,audit_ledgers=True,competition=obj["competition"])
                    if obj.get("experimental_competition_context",False):
                        scope={"IPL":"IPL","ILT20":"ILT20","ODI":"ODI"}.get(obj["competition"])
                        if scope is None:return response(409,{"error":"No competition context for this competition"})
                        context_bucket=os.environ.get("UNIVERSAL_CONTEXT_BUCKET")
                        context_key=os.environ.get(f"UNIVERSAL_{scope}_CONTEXT_KEY")
                        context_sha=os.environ.get(f"UNIVERSAL_{scope}_CONTEXT_SHA256")
                        if not all((context_bucket,context_key,context_sha)):
                            return response(409,{"error":"Experimental competition context not configured"})
                        context_path=root/"competition-context.json"
                        S3.download_file(context_bucket,context_key,str(context_path))
                        kwargs.update(competition_context_path=context_path,competition_context_sha256=context_sha)
                        if obj.get("experimental_phase_adjustment",False):
                            phase_bucket=os.environ.get("UNIVERSAL_PHASE_BUCKET")
                            phase_key=os.environ.get("UNIVERSAL_PHASE_KEY")
                            if not phase_bucket or not phase_key:
                                return response(409,{"error":"Experimental phase artifact is not configured"})
                            phase_path=root/"phase-diagnostic.json"
                            S3.download_file(phase_bucket,phase_key,str(phase_path))
                            kwargs["phase_artifact"]=phase_path
                    if "fantasy_shrinkage" in obj:
                        path, digest, _ = _calibration_file(root, "fantasy-shrinkage.json",
                                                           obj["fantasy_shrinkage"])
                        kwargs.update(fantasy_shrinkage_path=path, fantasy_shrinkage_sha256=digest)
                    if "player_dispersion" in obj:
                        path, digest, source_digest = _calibration_file(root, "player-dispersion.json",
                                                           obj["player_dispersion"], require_source=True)
                        kwargs.update(player_dispersion_path=path, player_dispersion_sha256=digest,
                                      player_dispersion_source_sha256=source_digest)
                    if "match_calibration" in obj:
                        spec = obj["match_calibration"]
                        if not isinstance(spec, dict) or set(spec) != {"artifacts"} or not isinstance(spec["artifacts"], list) or not 1 <= len(spec["artifacts"]) <= 2:
                            raise ValueError("Match calibration requires one or two artifacts")
                        paths, digests, sources = [], [], []
                        for index, artifact in enumerate(spec["artifacts"]):
                            if not isinstance(artifact, dict) or artifact.get("target") not in ("team_total", "wickets"):
                                raise ValueError("Match calibration target must be team_total or wickets")
                            path, digest, source_digest = _calibration_file(
                                root, f"match-calibration-{index}.json", artifact,
                                require_source=True, target=artifact["target"])
                            paths.append(path)
                            digests.append(digest)
                            sources.append(source_digest)
                        kwargs.update(match_calibration_paths=paths,
                                      match_calibration_sha256s=digests,
                                      match_calibration_source_sha256s=sources)

                specialist_status=None
                if matchday and (auto_requested or ensemble_requested):
                    if owner in (None,research_records.PUBLIC_OWNER):
                        specialist_status="authenticated_session_required"
                    elif obj.get("allow_population_prior",False) or kwargs.get("phase_artifact") is not None:
                        specialist_status="incompatible_delivery_override"
                    else:
                        from gl_engine.intelligence.specialist_runtime import acquire
                        historical=load_evidence(root/f"{stem}-evidence.json")
                        teams=[[historical.resolve(p.name,p.id)["id"] for p in side] for side in (f.team_a,f.team_b)]
                        prediction,digest,specialist_status=acquire(S3,f,*teams,specialist=standalone or "fusion",competition=obj.get("competition"))
                        if prediction is not None:
                            kwargs.update(ensemble_prediction=prediction,ensemble_manifest_sha256=digest)
                    if specialist_status=="worker_pending":
                        return response(202,{"specialist_runtime":{"status":"worker_pending","applied":False},"retry_after_seconds":2})
                    if ensemble_requested and specialist_status!="applied":
                        return response(409,{"error":"Trained specialist ensemble unavailable for fixture","status":specialist_status})
                result=analyze_fixture(f,directory=root,n_sims=n,seed=seed,allow_population_prior=obj.get("allow_population_prior",False),strict_matchday_gate=obj.get("strict_matchday_gate",False),thresholds=obj.get("thresholds"),lower_thresholds=obj.get("lower_thresholds"),**kwargs)
                if specialist_status is not None:
                    result["specialist_runtime"]={"status":specialist_status,"applied":specialist_status=="applied"}
                    if specialist_status=="applied":
                        result["specialist_runtime"]["manifest_sha256"]=kwargs["ensemble_manifest_sha256"]
                if matchday:result["competition"]=obj["competition"]
                if context_result is not None:result["t20_scenario_context"]=context_result
                if candidate_result is not None:
                    result["research_model_binding"]=candidate_result
                    if specialist_status=="applied":result["research_model_binding"]["usage"]="historical_evidence_and_opportunities_only"
                elif auto_requested:result["research_model_binding"]={"id":"incumbent","status":"NO_ELIGIBLE_NEWER_CANDIDATE_FOR_FIXTURE_CUTOFF","production_promoted":False}
                if matchday:
                    from gl_engine.intelligence import matchday_research_methods as methods
                    if obj.get("research_specialists",candidate is not None):
                        result["multi_specialist_research"]=methods.specialists(result)
                    if "tactical_state" in obj:
                        state=obj["tactical_state"]
                        if (not isinstance(state,dict) or not isinstance(state.get("bowler_ids"),list)
                                or state.get("batter_id") not in result["player_ids"]
                                or any(pid not in result["player_ids"] for pid in state["bowler_ids"])):
                            raise ValueError("Tactical players must belong to the supplied match XI")
                        # Actual pre-match model probabilities; no fabricated action distribution.
                        result["tactical_research"]=methods.tactics(load_model(root/f"{stem}.json"),state,venue=f.venue)
                    if "weather_context" in obj:
                        result["weather_research"]=methods.weather(obj["weather_context"])
            _cal=_calibration_receipt(S3,BUCKET)
            result.update({"research_only":True,"live_xi_verified":False,"full_fantasy_calibrated":_cal["full_fantasy_calibrated"],"player_sim_walkforward_calibrated":_cal["player_sim_walkforward_calibrated"],"historical_field_model_calibrated":_cal["historical_field_model_calibrated"],"prospective_rank_certified":_cal["prospective_rank_certified"],"prospective_reconciliation_reported":_cal["prospective_reconciliation_reported"],"prospective_rank_probability_calibrated":_cal["prospective_rank_probability_calibrated"],"actual_calibration_established":_cal["actual_calibration_established"],"calibration_scope":"S3_RECEIPT_PROSPECTIVE_CERTIFIED" if _cal["full_fantasy_calibrated"] else ("S3_RECEIPT_HISTORICAL_AND_WALKFORWARD" if (_cal["player_sim_walkforward_calibrated"] or _cal["historical_field_model_calibrated"]) else "UNCALIBRATED"),"source_sha256":DIGEST})
            if owner is not None:result["storage"]=research_records.save(S3,BUCKET,owner,"analysis",f.match_id,obj,result)
            return response(200,result)
        return response(404,{"error":"Unknown research resource"})
    except (ValueError,TypeError,KeyError) as exc:
        return response(400,{"error":str(exc)[:1000]})
    except Exception as exc:
        print(json.dumps({"error_type":type(exc).__name__,"route":path}))
        return response(503,{"error":"Research runtime unavailable"})
