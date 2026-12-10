from fastapi.testclient import TestClient
from api import index

def configure(monkeypatch, *, include="1"):
    monkeypatch.setenv("LIVE_ENABLED","1")
    monkeypatch.setenv("POC_TOKEN","fixture")
    monkeypatch.setenv("RAG_DB_BACKEND","postgres")
    monkeypatch.setenv("RAG_INCLUDE_SOURCE_TEXT",include)
    monkeypatch.setattr(index,"take_live_slot",lambda:True)
    monkeypatch.setattr(index.graph,"invoke",lambda *a,**k:{
        "route":"prevention","answer":"fixture","evidence":[
            {"id":"a","source":"fixture.pdf","page":1,"content":"x"*1601}
        ],"usage":{"embedding_calls":1,"llm_calls":1}
    })

def test_excerpt_opt_in_and_bounded(monkeypatch):
    configure(monkeypatch)
    response=TestClient(index.app).post("/api/query",json={"question":"test","live":True},
                                       headers={"Authorization":"Bearer fixture"})
    assert response.status_code==200
    assert response.headers["cache-control"]=="no-store"
    source=response.json()["sources"][0]
    assert source["source_excerpt"]=="x"*1600
    assert source["source_excerpt_truncated"] is True

def test_excerpt_disabled_and_unauthorized(monkeypatch):
    configure(monkeypatch,include="0")
    client=TestClient(index.app)
    assert client.post("/api/query",json={"question":"test","live":True}).status_code==403
    response=client.post("/api/query",json={"question":"test","live":True},
                         headers={"Authorization":"Bearer fixture"})
    assert "source_excerpt" not in response.json()["sources"][0]
    monkeypatch.setenv("RAG_INCLUDE_SOURCE_TEXT","1")
    response=client.post("/api/query",json={"question":"test","live":False})
    assert "source_excerpt" not in response.json()["sources"][0]
