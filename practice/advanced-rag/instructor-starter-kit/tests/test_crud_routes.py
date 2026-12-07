"""CRUD route tests. No network, credentials or shared DB are used."""
from contextlib import contextmanager
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import crud

AUTH = {"Authorization": "Bearer fixture-token"}
NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class FakeCursor:
    def __init__(self, db):
        self.db, self.rows = db, []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def execute(self, query, params):
        statement = query.as_string(None)
        assert '"fixture_schema"."crud_test"' in statement
        if statement.startswith("SELECT"):
            if "ORDER BY" in statement:
                limit = params[-1]
                ids = sorted(self.db, reverse=True)
                if len(params) == 2:
                    ids = [i for i in ids if i < params[0]]
                self.rows = [self.db[i] for i in ids[:limit]]
            else:
                self.rows = [self.db[params[0]]] if params[0] in self.db else []
        elif statement.lstrip().startswith("INSERT"):
            item_id = max(self.db, default=0) + 1
            self.db[item_id] = (item_id, params[0], NOW)
            self.rows = [self.db[item_id]]
        elif statement.startswith("UPDATE"):
            content, item_id = params
            if item_id in self.db:
                self.db[item_id] = (item_id, content, self.db[item_id][2])
                self.rows = [self.db[item_id]]
        elif statement.startswith("DELETE"):
            row = self.db.pop(params[0], None)
            self.rows = [(row[0],)] if row else []
        else:
            raise AssertionError("unexpected SQL")

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, db):
        self.db = db

    def cursor(self):
        return FakeCursor(self.db)

    def commit(self):
        pass


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv("CRUD_ENABLED", "1")
    monkeypatch.setenv("CRUD_API_TOKEN", "fixture-token")
    monkeypatch.setenv("DB_SCHEMA", "fixture_schema")
    data, calls = {}, []

    @contextmanager
    def connect():
        calls.append(True)
        yield FakeConnection(data)

    monkeypatch.setattr(crud, "get_connection", connect)
    app = FastAPI()
    app.include_router(crud.router)
    return TestClient(app), data, calls


@pytest.mark.parametrize("method,path,body", [
    ("GET", "/api/crud/health", None),
    ("GET", "/api/crud", None),
    ("GET", "/api/crud/1", None),
    ("POST", "/api/crud", {"content": "fixture"}),
    ("PATCH", "/api/crud/1", {"content": "fixture"}),
    ("DELETE", "/api/crud/1", None),
])
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_unauthorized_never_connects(setup, method, path, body, headers):
    client, _, calls = setup
    assert client.request(method, path, json=body, headers=headers).status_code == 403
    assert calls == []


def test_crud_roundtrip(setup):
    client, db, _ = setup
    assert client.get("/api/crud/health", headers=AUTH).json()["database_connected"]
    created = client.post("/api/crud", json={"content": "fixture"}, headers=AUTH)
    assert created.status_code == 201
    item_id = created.json()["id"]
    path = f"/api/crud/{item_id}"
    read = client.get(path, headers=AUTH)
    assert read.status_code == 200 and read.json()["content"] == "fixture"
    assert read.headers["cache-control"] == "no-store"
    updated = client.patch(path, json={"content": "changed"}, headers=AUTH)
    assert updated.status_code == 200 and updated.json()["content"] == "changed"
    assert client.get("/api/crud", headers=AUTH).json()["items"][0]["content"] == "changed"
    assert client.delete(path, headers=AUTH).status_code == 200
    assert client.get(path, headers=AUTH).status_code == 404
    assert client.delete(path, headers=AUTH).status_code == 404
    assert db == {}


def test_pagination_and_validation(setup):
    client, db, calls = setup
    for i in range(1, 5):
        db[i] = (i, str(i), NOW)
    response = client.get("/api/crud?limit=2", headers=AUTH)
    assert response.status_code == 200
    assert [r["id"] for r in response.json()["items"]] == [4, 3]
    assert response.json()["next_before_id"] == 3
    assert [r["id"] for r in client.get("/api/crud?limit=2&before_id=3", headers=AUTH).json()["items"]] == [2, 1]
    for path in ["/api/crud/0", "/api/crud?limit=101", "/api/crud?before_id=-1"]:
        assert client.get(path, headers=AUTH).status_code == 422
    assert client.patch("/api/crud/1", json={"content": "x"*1001}, headers=AUTH).status_code == 422
    assert client.patch("/api/crud/999", json={"content": "x"}, headers=AUTH).status_code == 404


def test_disabled(setup, monkeypatch):
    client, _, calls = setup
    monkeypatch.setenv("CRUD_ENABLED", "0")
    assert client.get("/api/crud", headers=AUTH).status_code == 403
    assert calls == []
