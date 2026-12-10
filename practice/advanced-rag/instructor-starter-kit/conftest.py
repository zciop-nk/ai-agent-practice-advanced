"""Offline suite boundary: apply before test modules import application or load .env."""
import os
import socket

import pytest
import psycopg

_PATCH = pytest.MonkeyPatch()

# Never inherit real credentials, backend, or feature switches in this process.
# The original environment is restored at pytest shutdown; files are untouched.
_PREFIXES = ("DB_", "PG", "SUPABASE_", "OPENAI_", "LANGSMITH_", "LANGCHAIN_",
             "RAG_", "AGENT_", "MCP_", "CRUD_", "POC_", "LIVE_", "CHAT_",
             "ONLINE_", "RETRIEVAL_", "INGEST_", "VERCEL_")
for _key in tuple(os.environ):
    if _key.startswith(_PREFIXES):
        _PATCH.delenv(_key, raising=False)
for _key, _value in {
    "PYTHON_DOTENV_DISABLED": "1",
    "RAG_DB_BACKEND": "supabase",
    "RAG_ANSWER_CHAIN": "legacy",
    "LIVE_ENABLED": "0",
    "CRUD_ENABLED": "0",
    "AGENT_LIVE_ENABLED": "0",
    "MCP_LIVE": "0",
    "LANGSMITH_TRACING": "false",
    "LANGCHAIN_TRACING_V2": "false",
    "AGENT_TRACING": "0",
}.items():
    _PATCH.setenv(_key, _value)

# Native libpq bypasses Python socket mocks. Block both public entry points.
def refuse_db(*args, **kwargs):
    raise AssertionError("offline regression: real PostgreSQL connection blocked")

_PATCH.setattr(psycopg, "connect", refuse_db)
_PATCH.setattr(psycopg.Connection, "connect", classmethod(refuse_db))
_PATCH.setattr(psycopg.AsyncConnection, "connect", classmethod(refuse_db))

_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex
def _loopback(address):
    return isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1", "localhost")

def _connect(sock, address, *args, **kwargs):
    if not _loopback(address):
        raise AssertionError("offline regression: external socket blocked")
    return _real_connect(sock, address, *args, **kwargs)

def _connect_ex(sock, address, *args, **kwargs):
    if not _loopback(address):
        raise AssertionError("offline regression: external socket blocked")
    return _real_connect_ex(sock, address, *args, **kwargs)

_PATCH.setattr(socket.socket, "connect", _connect)
_PATCH.setattr(socket.socket, "connect_ex", _connect_ex)

def pytest_unconfigure(config):
    _PATCH.undo()
