"""Bounded, provenance-preserving evidence retrieval; no vector/LLM claim by default."""
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
import re


@dataclass(frozen=True)
class EvidenceDocument:
    key: str
    player_id: str
    text: str
    observed_at: str
    source: str
    source_sha256: str
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        if not re.fullmatch(r"[A-Za-z0-9_:-]{1,128}", self.key):
            raise ValueError("Invalid evidence key")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", self.player_id):
            raise ValueError("Invalid canonical player ID")
        if not self.text.strip() or len(self.text) > 20000:
            raise ValueError("Evidence text is empty or too large")
        if not self.source.strip() or not re.fullmatch(r"[0-9a-f]{64}", self.source_sha256):
            raise ValueError("Evidence source and SHA-256 required")
        try:
            datetime.fromisoformat(self.observed_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Evidence observation time must be ISO-8601") from exc


class EvidenceIndex:
    """Small local evidence index; exact-ID and keyword retrieval with citations.

    This is not a FAISS claim. An optional vector adapter can be added later only
    with a versioned, authorized embedding artifact and independent evaluation.
    """

    def __init__(self, documents, *, rewriter=None):
        if not isinstance(documents, (list, tuple)) or len(documents) > 10000:
            raise ValueError("Evidence index requires 0-10000 documents")
        self.documents = tuple(documents)
        if len({document.key for document in self.documents}) != len(self.documents):
            raise ValueError("Duplicate evidence keys")
        if any(not isinstance(document, EvidenceDocument) for document in self.documents):
            raise TypeError("All documents must be EvidenceDocument instances")
        self.rewriter = rewriter

    def query(self, *, player_id=None, text=None, limit=5, approved_rewrite=False):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Evidence result limit must be 1-100")
        if approved_rewrite and self.rewriter is None:
            raise ValueError("Approved evidence rewriter is not configured")
        if player_id is not None:
            candidates = [d for d in self.documents if d.player_id == player_id]
        else:
            needle = (text or "").casefold().strip()
            candidates = [d for d in self.documents if not needle or needle in d.text.casefold()
                          or needle in d.player_id.casefold()]
        candidates = sorted(candidates, key=lambda d: d.observed_at, reverse=True)[:limit]
        citations = [{"key": d.key, "source": d.source, "source_sha256": d.source_sha256,
                      "observed_at": d.observed_at} for d in candidates]
        result = {"status": "EVIDENCE_FOUND" if candidates else "NO_EVIDENCE",
                  "documents": [{"key": d.key, "player_id": d.player_id, "text": d.text,
                                 "observed_at": d.observed_at, "source_sha256": d.source_sha256,
                                 **d.metadata} for d in candidates],
                  "citations": citations, "llm_used": False}
        if approved_rewrite:
            result["answer"] = self.rewriter(text or player_id or "", [d.text for d in candidates])
            result["llm_used"] = True
        return result


def document_digest(document: EvidenceDocument) -> str:
    return hashlib.sha256(document.text.encode()).hexdigest()
