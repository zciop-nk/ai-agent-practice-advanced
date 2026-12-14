"""Run against your own deployment only. Reads the local ignored .env.
No secrets or existing row contents are printed. Creates and deletes one unique test row.
Requires explicit --write confirmation; no destructive request to any other row.
"""
import argparse
import uuid
from pathlib import Path

import httpx
from dotenv import dotenv_values

p = argparse.ArgumentParser()
p.add_argument("--url", default="https://ai-agent-practice-advanced.vercel.app")
p.add_argument("--write", action="store_true", help="Create, update and delete one unique test record")
args = p.parse_args()
if args.url.rstrip("/") not in {"https://ai-agent-practice-advanced.vercel.app", "http://127.0.0.1:8000"}:
    raise SystemExit("Only the personal deployment or local API is allowed.")
cfg = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
token = cfg.get("CRUD_API_TOKEN")
if not token:
    raise SystemExit("CRUD_API_TOKEN missing from local .env")
auth = {"Authorization": "Bearer " + token}
passed = []
def check(name, response, expected):
    if response.status_code != expected:
        raise RuntimeError(f"{name}: HTTP {response.status_code}, expected {expected}")
    passed.append(name)
    print(f"PASS {name}: HTTP {expected}")
    return response.json()

with httpx.Client(base_url=args.url.rstrip("/"), timeout=45, follow_redirects=False) as c:
    check("health", c.get("/api/health"), 200)
    check("CRUD no token", c.get("/api/crud/health"), 403)
    check("CRUD wrong token", c.get("/api/crud/health", headers={"Authorization":"Bearer invalid-" + uuid.uuid4().hex}), 403)
    if not (check("CRUD DB connection", c.get("/api/crud/health", headers=auth), 200)["database_connected"]):raise AssertionError("scripts/crud_smoke.py:35 check failed")
    q = check("RAG MOCK", c.post("/api/query", json={"question":"helmet rule","live":False}), 200)
    if not (q["mode"] == "MOCK" and q["usage"]["llm_calls"] == 0 and q["usage"]["embedding_calls"] == 0):raise AssertionError("scripts/crud_smoke.py:37 check failed")
    check("RAG LIVE blocked", c.post("/api/query", json={"question":"test","live":True}), 403)
    check("CRUD list unauthorized", c.get("/api/crud"), 403)
    check("CRUD list", c.get("/api/crud?limit=1", headers=auth), 200)
    check("Agent policy", c.get("/api/agent/policy"), 200)
    check("PDF policy", c.get("/api/documents/policy"), 200)
    if args.write:
        marker = "CRUD smoke " + uuid.uuid4().hex
        item_id = None
        try:
            row = check("INSERT", c.post("/api/crud", headers=auth, json={"content":marker}), 201)
            item_id = row["id"]
            path = f"/api/crud/{item_id}"
            if not (row["content"] == marker):raise AssertionError("scripts/crud_smoke.py:50 check failed")
            if not (check("READ", c.get(path, headers=auth), 200)["content"] == marker):raise AssertionError("scripts/crud_smoke.py:51 check failed")
            check("UPDATE unauthorized", c.patch(path, json={"content":"unauthorized"}), 403)
            if not (check("UPDATE", c.patch(path, headers=auth, json={"content":marker+" updated"}), 200)["content"] == marker+" updated"):raise AssertionError("scripts/crud_smoke.py:53 check failed")
            if not (check("READ updated", c.get(path, headers=auth), 200)["content"] == marker+" updated"):raise AssertionError("scripts/crud_smoke.py:54 check failed")
            check("DELETE unauthorized", c.delete(path), 403)
            check("DELETE", c.delete(path, headers=auth), 200)
            check("READ deleted", c.get(path, headers=auth), 404)
            item_id = None
        finally:
            if item_id is not None:
                try:
                    current = c.get(f"/api/crud/{item_id}", headers=auth)
                    if current.status_code == 200 and current.json().get("content") in {marker,marker+" updated"}:
                        cleanup = c.delete(f"/api/crud/{item_id}", headers=auth)
                        print("Test record cleanup:", cleanup.status_code)
                    else:
                        print("Cleanup skipped: record not verified.")
                except Exception:
                    print("Cleanup could not be verified. Check only test record ID", item_id)
print(f"ALL {len(passed)} CHECKS PASS")
