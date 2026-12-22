"""Grounded, read-only research analyst over structured evidence tools.

No arbitrary SQL, eval, model-generated facts or hidden provider calls. Responses
are deterministic summaries of returned evidence unless an approved Bedrock model
is explicitly configured and its response can be grounded in the same citations.
"""
import os
import re


class ResearchAnalyst:
    def __init__(self, *, diagnostics_loader, fixture_loader=None, llm=None, evidence_index=None):
        self.diagnostics_loader = diagnostics_loader
        self.fixture_loader = fixture_loader
        self.llm = llm
        self.evidence_index = evidence_index

    def query_evidence(self, *, player_id=None, text=None, limit=5):
        """Return cited structured evidence without an invented RAG/vector claim."""
        if self.evidence_index is None:
            return {"status": "EVIDENCE_INDEX_NOT_CONFIGURED", "documents": [], "citations": [], "llm_used": False}
        return self.evidence_index.query(player_id=player_id, text=text, limit=limit)

    def ask(self, question):
        if not isinstance(question, str) or not 3 <= len(question.strip()) <= 1000:
            raise ValueError("Question must be 3-1000 characters")
        query = question.lower()
        evidence = []
        if any(term in query for term in ("shap", "feature", "driver", "importance", "model")):
            evidence.append(self.diagnostics_loader("explainability"))
        if any(term in query for term in ("drift", "distribution", "psi", "ks", "shift")):
            evidence.append(self.diagnostics_loader("drift"))
        if any(term in query for term in ("calibration", "probability", "log loss", "brier", "ece")):
            evidence.append(self.diagnostics_loader("calibration"))
        if any(term in query for term in ("pca", "variance", "missing", "svd")):
            evidence.append(self.diagnostics_loader("pca"))
        if any(term in query for term in ("fixture", "match", "team", "recent", "upcoming")) and self.fixture_loader is not None:
            evidence.append(self.fixture_loader())
        if not evidence:
            evidence.append(self.diagnostics_loader("explainability"))
        citations = [{"kind": row["kind"], "artifact_key": row["artifact_key"],
                      "artifact_sha256": row["artifact_sha256"], "evidence_sha256": row["evidence_sha256"]}
                     for row in evidence]
        answer = self._grounded_summary(query, evidence)
        if self.llm is not None and os.environ.get("BEDROCK_MODEL_ID"):
            # Approved Bedrock may rewrite only the supplied evidence summary.
            answer = self.llm(question=question, evidence=answer, citations=citations)
        return {"status": "EVIDENCE_GROUNDED_RESEARCH_NOT_PREDICTION",
                "answer": answer, "citations": citations,
                "guardrails": "No causal, guaranteed, fantasy or contest-ranking claim",
                "llm_used": bool(self.llm is not None and os.environ.get("BEDROCK_MODEL_ID"))}

    @staticmethod
    def _grounded_summary(query, evidence):
        sections = []
        for row in evidence:
            kind = row["kind"]
            doc = row["document"]
            if kind == "explainability":
                effects = doc.get("feature_effects", [])[:5]
                sections.append("Top SHAP drivers: " + "; ".join(
                    f"{item['feature']} mean |SHAP|={item['mean_abs_shap']:.5f}" for item in effects)
                    + f". Artifact SHA-256 {row['artifact_sha256']}.")
            elif kind == "pca":
                sections.append("PCA explained variance: " + str(doc.get("explained_variance_ratio"))
                                + f"; reconstruction RMSE={doc.get('reconstruction_rmse')}.")
            elif kind == "drift":
                sections.append("Drift evidence status: " + str(doc.get("alert_status", "OBSERVED_DISTRIBUTION_DIAGNOSTIC"))
                                + f"; {len(doc.get('features', []))} feature summaries.")
            elif kind == "calibration":
                current = doc.get("uncalibrated", {}).get("CONFIRMATION", {})
                calibrated = doc.get("calibrated", {}).get("CONFIRMATION", {})
                sections.append(f"Confirmation log loss uncalibrated={current.get('log_loss')}, calibrated={calibrated.get('log_loss')}; "
                                f"Brier uncalibrated={current.get('brier')}, calibrated={calibrated.get('brier')}.")
            elif kind == "fixtures":
                sections.append(f"Fixture evidence contains {doc.get('count', 0)} records for {doc.get('date', 'requested date')}.")
        return " ".join(sections)
