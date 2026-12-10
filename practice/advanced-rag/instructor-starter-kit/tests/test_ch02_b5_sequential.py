"""Chapter 02 B5: regular API sequential LCEL path; no external calls."""
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from api import index as api
from api.rag_lcel import RagAnswer
from scripts import personal_postgres as pg
from tests.offline_helpers import offline  # noqa: F401

EVIDENCE = {"id": "FALL-01", "source": "fixture.pdf", "page": 2,
            "content": "안전대를 착용한다.", "similarity": 0.9}
HEADERS = {"Authorization": "Bearer fixture-token"}

@pytest.fixture
def setup(monkeypatch):
    for k, v in {"RAG_ANSWER_CHAIN": "lcel", "LIVE_ENABLED": "1",
                 "POC_TOKEN": "fixture-token", "CHAT_MODEL": "test-model",
                 "LIVE_MAX_REQUESTS": "1", "RAG_GROUNDING_MODE": "rules",
                 "RAG_GROUNDING_FAILURE": "error", "RAG_DATA_MODE": "legacy",
                 "RAG_DB_BACKEND": "postgres", "RAG_PROFILE": "0",
                 "RAG_INCLUDE_SOURCE_TEXT": "0"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(api, "_live_admitted", 0)
    calls = []
    def retrieve(state):
        calls.append(("retrieve", state["route"]))
        return {"evidence": [EVIDENCE.copy()], "usage": {"embedding_calls": 1, "llm_calls": 0}}
    monkeypatch.setattr(api, "retrieve", retrieve)
    # The regular LCEL endpoint must not invoke the graph.
    def forbidden(*a, **kw):
        pytest.fail("unexpected graph invocation")
    monkeypatch.setattr(api.graph, "invoke", forbidden)
    return TestClient(api.app), calls

def install_model(monkeypatch, calls, citation="FALL-01", fail=False):
    class Model:
        def __init__(self, **kwargs):
            assert kwargs["max_retries"] == 0
            assert kwargs["timeout"] == api.LIVE_TIMEOUT_CHAT_S
            calls.append("init")
        def with_structured_output(self, schema, **kwargs):
            assert schema is RagAnswer and kwargs["strict"] is True
            def invoke(_):
                calls.append("invoke")
                if fail:
                    raise RuntimeError("fixture upstream failure")
                return {"parsed": RagAnswer(decision="ANSWER",
                    answer=f"안전대를 착용한다. [출처: {citation}]",
                    citations=[citation]), "parsing_error": None,
                    "raw": AIMessage(content="", usage_metadata={
                        "input_tokens": 12, "output_tokens": 5, "total_tokens": 17})}
            return RunnableLambda(invoke)
    monkeypatch.setattr("langchain_openai.ChatOpenAI", Model)

def post(client, question="법령 기준", live=True, headers=HEADERS):
    return client.post("/api/query", json={"question": question, "live": live}, headers=headers)

def test_b5_success_sequential_source_and_usage(setup, monkeypatch):
    client, calls = setup
    install_model(monkeypatch, calls)
    response = post(client)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["mode"] == "LIVE" and data["route"] == "regulation"
    assert data["answer_status"] == "ANSWER"
    assert data["cited_source_ids"] == ["FALL-01"]
    assert [(s["id"], s["source"], s["page"]) for s in data["sources"]] == [("FALL-01", "fixture.pdf", 2)]
    assert data["usage"]["embedding_calls"] == data["usage"]["llm_calls"] == 1
    assert data["usage"]["input_tokens"] == 12
    assert calls == [("retrieve", "regulation"), "init", "invoke"]

def test_b5_unknown_citation_rejected(setup, monkeypatch):
    client, calls = setup
    install_model(monkeypatch, calls, citation="UNKNOWN")
    response = post(client)
    assert response.status_code == 503
    assert "UNKNOWN" not in response.text
    assert calls.count("invoke") == 1

def test_b5_empty_evidence_no_model(setup, monkeypatch):
    client, calls = setup
    monkeypatch.setattr(api, "retrieve", lambda state: {"evidence": [], "usage": {"embedding_calls": 1, "llm_calls": 0}})
    install_model(monkeypatch, calls)
    data = post(client, question="예방").json()
    assert data["route"] == "prevention" and data["answer_status"] == "ABSTAIN"
    assert data["sources"] == data["cited_source_ids"] == []
    assert data["usage"]["llm_calls"] == 0 and calls == []

def test_b5_schema_mismatch_before_provider(setup, monkeypatch):
    client, calls = setup
    # Restore real retrieval, and exercise the actual personal DB config guard.
    monkeypatch.setattr(api, "retrieve", ORIGINAL_RETRIEVE)
    monkeypatch.setenv("DB_SCHEMA", "ax2_fixture")
    monkeypatch.setenv("DB_USER", "ax2_wrong_user")
    monkeypatch.setenv("RAG_PERSONAL_REUSE_CONNECTION", "0")
    monkeypatch.setenv("RAG_PERSONAL_MULTIHOP", "0")
    monkeypatch.setenv("RAG_PERSONAL_RERANKER", "off")
    monkeypatch.setenv("RAG_PERSONAL_RANKING", "vector")
    def forbidden(*a, **kw):
        pytest.fail("provider or database connection attempted")
    monkeypatch.setattr("langchain_openai.OpenAIEmbeddings", forbidden)
    monkeypatch.setattr("psycopg.connect", forbidden)
    install_model(monkeypatch, calls)
    assert post(client).status_code == 503
    assert calls == []

ORIGINAL_RETRIEVE = api.retrieve

def test_b5_auth_and_request_limit(setup, monkeypatch):
    client, calls = setup
    install_model(monkeypatch, calls)
    assert post(client, headers={}).status_code == 403
    assert calls == []
    assert post(client).status_code == 200
    assert post(client).status_code == 429
    assert calls.count("invoke") == 1

def test_b5_model_failure_no_retry(setup, monkeypatch):
    client, calls = setup
    install_model(monkeypatch, calls, fail=True)
    assert post(client).status_code == 503
    assert calls.count("invoke") == 1

@pytest.mark.parametrize("question,route", [("법령", "regulation"), ("예방", "prevention")])
def test_b5_mock_no_provider(setup, monkeypatch, question, route):
    client, calls = setup
    monkeypatch.setattr(api, "retrieve", ORIGINAL_RETRIEVE)
    install_model(monkeypatch, calls)
    response = post(client, question, live=False, headers={})
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "MOCK" and data["route"] == route
    assert data["sources"] == []
    assert data["usage"] == {"embedding_calls": 0, "llm_calls": 0}
    assert calls == []
