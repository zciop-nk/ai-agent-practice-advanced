
from fastapi.testclient import TestClient
from api.index import app

def test_retrieval_eval_endpoint_is_offline():
    response=TestClient(app).get("/api/quality/retrieval-evaluate")
    assert response.status_code==200
    result=response.json()
    assert result["mode"]=="OFFLINE"
    assert result["external_calls"]==0
    assert len(result["policies"])==5
    assert all(not v["live_promotion_allowed"] for v in result["promotion_gate"].values())
