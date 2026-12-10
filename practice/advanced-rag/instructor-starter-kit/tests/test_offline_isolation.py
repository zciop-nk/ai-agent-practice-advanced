"""Regression guard for accidental real database access."""
import os
import pytest
import psycopg
import httpx
from scripts import ingest, personal_postgres as pg
from tests import pdf_fixtures as fx
from tests.test_pdf_quality import KO_PAGES
from unittest.mock import Mock

def test_offline_defaults():
    assert os.environ["PYTHON_DOTENV_DISABLED"] == "1"
    assert os.environ["RAG_DB_BACKEND"] == "supabase"
    assert os.environ["RAG_ANSWER_CHAIN"] == "legacy"
    assert not os.getenv("DB_PASSWORD")

def test_native_db_blocked():
    with pytest.raises(AssertionError, match="real PostgreSQL"):
        psycopg.connect("host=127.0.0.1")
    with pytest.raises(AssertionError, match="real PostgreSQL"):
        psycopg.Connection.connect("host=127.0.0.1")

def test_injected_http_cannot_reach_personal_db(tmp_path, monkeypatch):
    p = tmp_path / "ko.pdf"
    p.write_bytes(fx.korean_tounicode_pdf(KO_PAGES))
    monkeypatch.setenv("RAG_DB_BACKEND", "postgres")
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-key")
    preflight = Mock(side_effect=AssertionError("must not connect"))
    store = Mock(side_effect=AssertionError("must not write"))
    http = Mock(side_effect=AssertionError("must not request"))
    monkeypatch.setattr(pg, "preflight", preflight)
    monkeypatch.setattr(pg, "store", store)
    code, report = ingest.run(p, approved=True, http_transport=httpx.MockTransport(http))
    assert code == 4 and report.stage == "db_preflight"
    preflight.assert_not_called()
    store.assert_not_called()
    http.assert_not_called()
