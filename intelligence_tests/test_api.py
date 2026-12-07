from fastapi import FastAPI
from fastapi.testclient import TestClient
from gl_engine.intelligence.api import router

def test_read_only_model_catalog():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    response = client.get("/api/intelligence/models")
    assert response.status_code == 200
    data = response.json()
    assert data["model_count"] == 36
    assert data["predictive_validation"] is False
    assert client.post("/api/intelligence/models", json={}).status_code == 405
