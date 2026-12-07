"""Direct research intelligence endpoints. No fabricated fallback or arbitrary code."""
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from ..admin_auth import require_admin
from .runtime import catalog
from .pipeline import Fixture, analyze_fixture, model_status, report_path, REPORT_VERSION

router=APIRouter(prefix="/api/intelligence",tags=["research-intelligence"])


@router.get("/models")
def list_intelligence_models():
    data=catalog()
    return {**data,"model_count":len(data["models"]),
            "predictive_validation":False,"data_injected":False,
            "runtime_scope":"LOCAL_PYTHON_RESEARCH"}


@router.get("/status")
def intelligence_status():
    return {"model_count":len(catalog()["models"]),"models":model_status(),
            "predictive_validation":False}


@router.post("/analyze",dependencies=[Depends(require_admin)])
def analyze(fixture: Fixture, simulations: int=Query(100,ge=2,le=1000),
            seed: int=Query(42,ge=0,lt=2**32)):
    try:
        return analyze_fixture(fixture,n_sims=simulations,seed=seed)
    except FileNotFoundError as exc:
        raise HTTPException(409,"Required delivery model is not installed") from exc
    except (ValueError,KeyError) as exc:
        raise HTTPException(422,str(exc)) from exc
    except (OSError,RuntimeError) as exc:
        raise HTTPException(503,"Intelligence execution unavailable; no substitute result") from exc


@router.get("/report/{match_id}")
def get_report(match_id: str):
    try:
        report=json.loads(report_path(match_id).read_text(encoding="utf-8"))
        if (report.get("schema_version")!=REPORT_VERSION or
                report.get("match_id")!=match_id or report.get("predictive_validation") is not False):
            raise ValueError("Invalid report")
        return report
    except FileNotFoundError as exc:
        raise HTTPException(404,"No analysis report for this fixture") from exc
    except (ValueError,OSError,AttributeError) as exc:
        raise HTTPException(503,"Invalid or unavailable analysis report") from exc
