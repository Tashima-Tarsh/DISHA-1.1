"""Public FAISS evidence queries stay bounded, cited and deterministic."""
import json

from tests.test_runtime_readiness import load_handler


def test_public_evidence_route_uses_loaded_faiss_store(monkeypatch, tmp_path):
    module=load_handler(monkeypatch,tmp_path)
    monkeypatch.setenv("FAISS_EVIDENCE_PREFIX","rag/v1/test")
    class Store:
        def query(self,text,*,player_id=None,limit=5):
            if player_id=="unknown":
                return {"status":"NO_EVIDENCE","documents":[],"citations":[],
                        "retrieval_backend":"FAISS_INDEX_FLAT_IP_COSINE","embedding_model":"amazon.titan-embed-text-v2:0","llm_used":False}
            assert text=="DP Hughes" and player_id is None and limit==1
            return {"status":"EVIDENCE_FOUND","documents":[{"key":"bbl:player:f3982af9","player_id":"f3982af9","text":"2494 observed runs"}],
                    "citations":[{"key":"bbl:player:f3982af9","source":"Cricsheet","source_sha256":"a"*64}],
                    "retrieval_backend":"FAISS_INDEX_FLAT_IP_COSINE","embedding_model":"amazon.titan-embed-text-v2:0","llm_used":False}
    monkeypatch.setattr(module,"faiss_store",lambda *args:Store(),raising=False)
    event={"httpMethod":"POST","pathParameters":{"proxy":"evidence/query"},"body":json.dumps({"question":"DP Hughes","limit":1})}
    result=module.handler(event,None)
    assert result["statusCode"]==200
    body=json.loads(result["body"])
    assert body["status"]=="EVIDENCE_FOUND" and body["llm_used"] is False
    assert "2494" in body["answer"] and body["citations"][0]["source_sha256"]=="a"*64
    monkeypatch.setattr(module.bbl_research,"expand_retrieved_evidence",lambda *args: {"status":"CHECKSUM_BOUND_SOURCE_HISTORY","players":[{"player_id":args[-1][0]["player_id"]}]})
    event["body"]=json.dumps({"question":"DP Hughes","limit":1,"include_source_history":True})
    result=module.handler(event,None)
    assert result["statusCode"]==200
    assert json.loads(result["body"])["source_history"]["players"][0]["player_id"]=="f3982af9"
    event["body"]=json.dumps({"question":"DP Hughes","player_id":"unknown"})
    result=module.handler(event,None)
    assert result["statusCode"]==200


def test_public_evidence_route_rejects_unbounded_or_invalid_requests(monkeypatch,tmp_path):
    module=load_handler(monkeypatch,tmp_path)
    for body in ({},{"question":"x","limit":0},{"question":"x","rewrite":True},{"question":"x","unexpected":1},{"question":"x","include_source_history":"true"}):
        event={"httpMethod":"POST","pathParameters":{"proxy":"evidence/query"},"body":json.dumps(body)}
        assert module.handler(event,None)["statusCode"]==400


def test_packaged_binding_makes_evidence_live_without_lambda_config_change(monkeypatch, tmp_path):
    module = load_handler(monkeypatch, tmp_path)
    monkeypatch.delenv("FAISS_EVIDENCE_PREFIX", raising=False)
    monkeypatch.setattr(module, "__file__", str(tmp_path / "index.py"))
    prefix = "rag/v1/bbl-players/" + "a" * 64
    (tmp_path / "evidence_index_binding.json").write_text(json.dumps({"prefix": prefix, "document_count": 540}))
    assert module.evidence_prefix() == prefix
    monkeypatch.setenv("FAISS_EVIDENCE_PREFIX", "rag/v1/bbl-players/" + "b" * 64)
    import pytest
    with pytest.raises(ValueError, match="conflicts"):
        module.evidence_prefix()
