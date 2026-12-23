"""Source archive expansion is independent of the FAISS vector count."""
import pytest
from gl_engine.intelligence import bbl_research


def test_exact_id_and_archive_match_references(monkeypatch):
    doc={"source":{"archive_sha256":"archive"},"players":{"a":{"recent_matches":[]}},
         "venues":{"Ground":{}},
         "match_index":[{"match_id":"123","date":"2026-01-01","venue":"Ground",
                         "teams":["A","B"],"squads":{"A":["a"],"B":["b"]},"sha256":"scorecard"},
                        {"match_id":"124","date":"2026-01-02","venue":"Ground",
                         "teams":["B","C"],"squads":{"B":["b"],"C":["c"]},"sha256":"other"}]}
    monkeypatch.setattr(bbl_research,"load",lambda *_:(doc,"manifest"))
    retrieved=[{"player_id":"a","source_sha256":"manifest","source_archive_sha256":"archive"}]
    result=bbl_research.expand_retrieved_evidence(None,"bucket","key",retrieved)
    assert result["coverage"]["archive_matches"]==2
    assert result["players"][0]["source_listed_matches"]==1
    match=result["players"][0]["match_references"][0]
    assert match["source_scorecard_sha256"]=="scorecard"
    assert match["opposition"]==["B"]
    assert match["squad_evidence"]=="SOURCE_LISTED_NOT_CONFIRMED_XI"
    retrieved[0]["source_sha256"]="wrong"
    with pytest.raises(ValueError,match="checksum mismatch"):
        bbl_research.expand_retrieved_evidence(None,"bucket","key",retrieved)
