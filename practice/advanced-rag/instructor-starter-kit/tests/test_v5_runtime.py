from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest
from api import index
from scripts import personal_postgres as pg

VECTOR = [1.0] + [0.0] * 1535
STATE = {"question": "test", "live": True, "route": "prevention"}

def test_reuse_one_verified_connection():
    conn = object()
    schema = "ax2_test"
    @contextmanager
    def connection():
        yield conn, schema
    with (
        patch.dict("os.environ", {"RAG_PERSONAL_REUSE_CONNECTION":"1", "RAG_PROFILE":"1"}),
        patch.object(pg,"connection",side_effect=connection) as opening,
        patch.object(pg,"preflight_on",return_value=3) as preflight,
        patch.object(pg,"search_on",return_value=[]) as search,
        patch.object(pg,"preflight") as legacy_preflight,
        patch.object(pg,"search") as legacy_search,
        patch("langchain_openai.OpenAIEmbeddings") as embedding,
        patch("api.index.counted_client") as client,
    ):
        client.return_value.__enter__.return_value = MagicMock()
        embedding.return_value.embed_documents.return_value = [VECTOR]
        result = index.retrieve_personal(STATE)
        opening.assert_called_once()
        preflight.assert_called_once_with(conn,schema)
        assert search.call_args.args[:2] == (conn,schema)
        legacy_preflight.assert_not_called()
        legacy_search.assert_not_called()
        assert result["usage"]["retrieval"]["connection_reused"] is True
        assert result["usage"]["timings_ms"]["db_connection_release"] >= 0

def test_reuse_preflight_failure_blocks_paid_call():
    @contextmanager
    def connection():
        yield object(),"ax2_test"
    with (
        patch.dict("os.environ", {"RAG_PERSONAL_REUSE_CONNECTION":"1"}),
        patch.object(pg,"connection",side_effect=connection),
        patch.object(pg,"preflight_on",side_effect=ValueError),
        patch.object(pg,"search_on") as search,
        patch("langchain_openai.OpenAIEmbeddings") as embedding,
    ):
        with pytest.raises(ValueError):
            index.retrieve_personal(STATE)
        embedding.assert_not_called()
        search.assert_not_called()

def test_embedding_count_mismatch_never_searches():
    with (
        patch.dict("os.environ", {"RAG_PERSONAL_REUSE_CONNECTION":"0"}),
        patch.object(pg,"preflight"),
        patch.object(pg,"search") as search,
        patch("langchain_openai.OpenAIEmbeddings") as embedding,
        patch("api.index.counted_client"),
    ):
        embedding.return_value.embed_documents.return_value = []
        with pytest.raises(ValueError,match="Embedding count mismatch"):
            index.retrieve_personal(STATE)
        search.assert_not_called()

def test_no_evidence_structured_abstention(monkeypatch):
    monkeypatch.setenv("RAG_ANSWER_CHAIN","lcel")
    with patch("langchain_openai.ChatOpenAI") as model:
        result=index.specialist({**STATE,"evidence":[]})
        assert result["answer_status"]=="ABSTAIN"
        assert result["cited_source_ids"]==[]
        model.assert_not_called()

def test_mock_contract_not_expanded(monkeypatch):
    monkeypatch.setenv("RAG_ANSWER_CHAIN","lcel")
    result=index.specialist({**STATE,"live":False,"evidence":[]})
    assert set(result)=={"answer"}
