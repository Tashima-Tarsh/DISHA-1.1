from gl_engine.intelligence.research_analyst import ResearchAnalyst


def artifact(kind):
    return {"kind": kind, "artifact_key": "gl_research/example.json", "artifact_sha256": "a" * 64,
            "evidence_sha256": "b" * 64,
            "document": {"feature_effects": [{"feature": "a", "mean_abs_shap": 1.0}]} if kind == "explainability" else
                         {"explained_variance_ratio": [0.8], "reconstruction_rmse": 0.1} if kind == "pca" else
                         {"features": [], "alert_status": "NORMAL"} if kind == "drift" else
                         {"uncalibrated": {"CONFIRMATION": {"log_loss": 1.7, "brier": .7}}, "calibrated": {"CONFIRMATION": {"log_loss": 1.6, "brier": .6}}}}


def test_analyst_grounds_answer_in_exact_artifact_citations():
    analyst = ResearchAnalyst(diagnostics_loader=artifact)
    result = analyst.ask("What are the SHAP feature drivers?")
    assert result["llm_used"] is False
    assert "mean |SHAP|=1.00000" in result["answer"]
    assert result["citations"][0]["artifact_sha256"] == "a" * 64
    assert result["status"] == "EVIDENCE_GROUNDED_RESEARCH_NOT_PREDICTION"


def test_analyst_drift_and_calibration_tools_are_read_only():
    analyst = ResearchAnalyst(diagnostics_loader=artifact)
    result = analyst.ask("How is calibration and probability drift?")
    assert {row["kind"] for row in result["citations"]} == {"drift", "calibration"}
    assert "uncalibrated=1.7" in result["answer"]


def test_analyst_rejects_empty_or_unbounded_questions():
    analyst = ResearchAnalyst(diagnostics_loader=artifact)
    for question in ("", "x" * 1001):
        try:
            analyst.ask(question)
            assert False
        except ValueError:
            pass
