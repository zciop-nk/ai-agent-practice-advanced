
import json
from unittest.mock import Mock
from fastapi.testclient import TestClient
from api.index import app,Query
from scripts.query_stream import stream_events

def decode(text):
    events=[]
    for block in text.strip().split("\n\n"):
        name,data=block.split("\n",1)
        events.append((name.removeprefix("event: "),json.loads(data.removeprefix("data: "))))
    return events

def test_mock_stream_matches_existing_contract():
    client=TestClient(app)
    body={"question":"법령","live":False}
    standard=client.post("/api/query",json=body).json()
    res=client.post("/api/query/stream",json=body)
    assert res.status_code==200
    events=decode(res.text)
    assert events[0]==("progress",{"stage":"accepted"})
    assert events[-1]==("result",standard)
    assert all(set(d)=={"stage"} for name,d in events[:-1] if name=="progress")

def test_live_requires_explicit_enable_and_authorization(monkeypatch):
    client=TestClient(app)
    monkeypatch.delenv("RAG_LIVE_PROGRESS_STREAM",raising=False)
    assert client.post("/api/query/stream",json={"question":"q","live":True}).status_code==403
    monkeypatch.setenv("RAG_LIVE_PROGRESS_STREAM","1")
    assert client.post("/api/query/stream",json={"question":"q","live":True}).status_code==403

def test_closing_stream_stops_next_stage():
    visited=[]
    def stages(*args,**kwargs):
        visited.append("route")
        yield {"route":"prevention"}
        visited.append("paid")
        yield {"answer":"private"}
    graph=Mock()
    graph.stream.side_effect=stages
    stream=stream_events(Query(question="q"),graph,Mock())
    next(stream)
    next(stream)
    stream.close()
    assert visited==["route"]

def test_stream_error_does_not_echo_private_details():
    graph=Mock()
    graph.stream.side_effect=ValueError("private secret")
    out="".join(stream_events(Query(question="q"),graph,Mock()))
    assert "private secret" not in out
    assert "QUERY_FAILED" in out
