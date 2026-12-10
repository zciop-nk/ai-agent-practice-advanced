"""B5 offline acceptance tests; no external model, DB or tracing."""
import pytest
from unittest.mock import Mock
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from api import index
from api.rag_lcel import RagAnswer, invoke
from scripts import personal_postgres as pg

E = {"id": "fixture:1:0", "source": "fixture.pdf", "page": 1, "content": "수량 8개"}
STATE = {"question": "수량", "live": True, "route": "prevention", "evidence": [E]}
def messages(s):
    return [("system", "synthetic only"), ("human", s["question"])]
def provider(parsed):
    m = Mock()
    call = Mock(return_value={"parsed": parsed, "raw": AIMessage(content="raw"), "parsing_error": None})
    m.with_structured_output.return_value = RunnableLambda(call)
    return m, call
def correct():
    return RagAnswer(decision="ANSWER", answer="8개 [출처: fixture:1:0]", citations=["fixture:1:0"])

@pytest.fixture(autouse=True)
def env(monkeypatch):
    for k,v in {"LANGSMITH_TRACING":"false","LANGCHAIN_TRACING_V2":"false",
                "RAG_ANSWER_CHAIN":"lcel","LIVE_ENABLED":"1","POC_TOKEN":"fixture-token",
                "LIVE_MAX_REQUESTS":"1","CHAT_MODEL":"fixture","RAG_DB_BACKEND":"postgres",
                "RAG_DATA_MODE":"legacy","ONLINE_INGEST_MODE":"off","RETRIEVAL_RPC":"poc_match_chunks"}.items():
        monkeypatch.setenv(k,v)
    monkeypatch.setattr(index,"_live_admitted",0)

def test_normal():
    m,c = provider(correct())
    result = invoke(m,STATE,messages)
    assert result["cited_source_ids"] == [E["id"]]
    assert result["answer_status"] == "ANSWER"
    assert c.call_count == 1

def test_unknown():
    m,c=provider(RagAnswer(decision="ANSWER",answer="8개 [출처: unknown]",citations=["unknown"]))
    with pytest.raises(ValueError,match="unknown evidence"):
        invoke(m,STATE,messages)
    assert c.call_count == 1

def test_inline_mismatch():
    m,c=provider(RagAnswer(decision="ANSWER",answer="8개 [출처: other]",citations=[E["id"]]))
    with pytest.raises(ValueError,match="inline citations"):
        invoke(m,STATE,messages)

def test_empty_evidence():
    m,c=provider(correct())
    assert invoke(m,{**STATE,"evidence":[]},messages)["answer_status"]=="ABSTAIN"
    m.with_structured_output.assert_not_called()
    c.assert_not_called()

def test_account_mismatch_before_model(monkeypatch):
    monkeypatch.setattr(pg,"preflight",Mock(side_effect=ValueError("identity mismatch")))
    embed=Mock()
    monkeypatch.setattr("langchain_openai.OpenAIEmbeddings",embed)
    with pytest.raises(ValueError):
        index.retrieve(STATE)
    embed.assert_not_called()

def test_live_contract_and_limit(monkeypatch):
    m,c=provider(correct())
    factory=Mock(return_value=m)
    monkeypatch.setattr("langchain_openai.ChatOpenAI",factory)
    retrieve=Mock(return_value={"evidence":[E],"usage":{"embedding_calls":1,"llm_calls":0}})
    monkeypatch.setattr(index,"retrieve_personal",retrieve)
    client=TestClient(index.app)
    body={"question":"수량","live":True}
    headers={"Authorization":"Bearer fixture-token"}
    r=client.post("/api/query",json=body,headers=headers)
    assert r.status_code==200, r.text
    data=r.json()
    assert data["sources"][0]["id"]==E["id"]
    assert data["sources"][0]["source"]==E["source"]
    assert data["sources"][0]["page"]==1
    assert "document_id" not in data["sources"][0]
    assert data["usage"]["llm_calls"]==1
    assert data["cited_source_ids"]==[E["id"]]
    assert factory.call_args.kwargs["max_retries"]==0
    assert client.post("/api/query",json=body,headers=headers).status_code==429
    assert c.call_count==1 and retrieve.call_count==1

def test_provider_failure_no_retry():
    m,c=provider(correct())
    c.side_effect=RuntimeError("fixture failure")
    with pytest.raises(RuntimeError):
        invoke(m,STATE,messages)
    assert c.call_count==1

def test_mock_contract(monkeypatch):
    factory=Mock()
    monkeypatch.setattr("langchain_openai.ChatOpenAI",factory)
    r=TestClient(index.app).post("/api/query",json={"question":"법령","live":False})
    assert r.status_code==200
    assert set(r.json())=={"mode","route","answer","sources","usage"}
    assert r.json()["usage"]=={"embedding_calls":0,"llm_calls":0}
    factory.assert_not_called()
