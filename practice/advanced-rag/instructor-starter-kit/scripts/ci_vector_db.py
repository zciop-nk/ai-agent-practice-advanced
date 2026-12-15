"""Actual pgvector / BM25 fixture, disposable CI database only. No private credentials."""
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter
import psycopg
from scripts.personal_postgres import search_on,search_hybrid_on,vector_literal

def main():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PARENT_CI_DB")!="1":
        raise RuntimeError("disposable CI only")
    args=dict(host="127.0.0.1",port=5432,dbname="parent_ci",user="postgres",password="ci-only-password",connect_timeout=5)
    query=[1.0]+[0.0]*1535
    rows=[]
    for i in range(128):
        v=[0.0]*1536
        v[0]=1.0 if i==0 else .1
        v[i+1]=0.0 if i==0 else 1.0
        rows.append((f"fixture-{i:03}", "fixture",1,"VPN-01 안전 기록" if i==0 else "다른 자료 "+str(i),vector_literal(v)))
    with psycopg.connect(**args) as conn:
        with conn.cursor() as c:
            c.execute("CREATE SCHEMA extensions")
            c.execute("CREATE EXTENSION vector WITH SCHEMA extensions")
            c.execute("CREATE ROLE ax2_vec_ci_user LOGIN")
            c.execute("GRANT USAGE ON SCHEMA extensions TO ax2_vec_ci_user")
            c.execute("CREATE SCHEMA ax2_vec_ci AUTHORIZATION ax2_vec_ci_user")
            c.execute("SET ROLE ax2_vec_ci_user")
            c.execute("CREATE TABLE ax2_vec_ci.poc_chunks(id text PRIMARY KEY,source text,page integer,content text,embedding extensions.vector(1536))")
            c.execute("ALTER TABLE ax2_vec_ci.poc_chunks ENABLE ROW LEVEL SECURITY")
            c.executemany("INSERT INTO ax2_vec_ci.poc_chunks VALUES (%s,%s,%s,%s,%s::extensions.vector)",rows)
            c.execute("""CREATE FUNCTION ax2_vec_ci.poc_match_chunks(q extensions.vector, k integer)
                RETURNS TABLE(id text,source text,page integer,content text,similarity double precision)
                LANGUAGE sql STABLE AS $$
                SELECT c.id,c.source,c.page,c.content,1-(c.embedding OPERATOR(extensions.<=>) q)
                FROM ax2_vec_ci.poc_chunks c ORDER BY c.embedding OPERATOR(extensions.<=>) q,c.id LIMIT k $$""")
            c.execute("ANALYZE ax2_vec_ci.poc_chunks")
    def run(conn,hybrid=False):
        with conn.cursor() as c:c.execute("SET LOCAL ROLE ax2_vec_ci_user")
        result=search_hybrid_on(conn,"ax2_vec_ci",[query],[["vpn-01"]],4) if hybrid else search_on(conn,"ax2_vec_ci",[query],4)
        if not (result[0]["id"]=="fixture-000"):raise RuntimeError("CI DB verification failed: check 1")
        if hybrid:
            if not ([x["id"] for x in result if x["channel"]=="keyword"]==["fixture-000"]):raise RuntimeError("CI DB verification failed: check 2")
        return result
    cold=[];warm=[];hybrid=[]
    for _ in range(5):
        t=perf_counter()
        with psycopg.connect(**args) as conn:reference=run(conn)
        cold.append((perf_counter()-t)*1000)
    with psycopg.connect(**args) as conn:
        for _ in range(5):
            t=perf_counter()
            with conn.transaction():
                if not (run(conn)==reference):raise RuntimeError("CI DB verification failed: check 3")
            warm.append((perf_counter()-t)*1000)
            t=perf_counter()
            with conn.transaction():run(conn,True)
            hybrid.append((perf_counter()-t)*1000)
        with conn.cursor() as c:
            c.execute("SET LOCAL ROLE ax2_vec_ci_user")
            c.execute("EXPLAIN (FORMAT JSON) SELECT id FROM ax2_vec_ci.poc_chunks ORDER BY embedding OPERATOR(extensions.<=>) %s::extensions.vector LIMIT 4",(vector_literal(query),))
            node=c.fetchone()[0][0]["Plan"]["Node Type"]
    from scripts.v21_local_acceptance import inspect_readonly
    with psycopg.connect(**args) as conn:
        conn.read_only=True
        with conn.cursor() as c:c.execute("SET LOCAL ROLE ax2_vec_ci_user")
        preflight=inspect_readonly(conn,"ax2_vec_ci",[
            {"id":"fixture-000","page":1,"content":"VPN-01 안전 기록"},
            {"id":"fixture-001","page":1,"content":"intentionally different"},
            {"id":"missing","page":1,"content":"missing"}])
        if not (preflight["read_only"] and preflight["registered_chunks"]==128):raise RuntimeError("CI DB verification failed: check 4")
        if not (preflight["exact_content_page_matches"]==1 and preflight["content_page_mismatches"]==1 and preflight["missing_pdf_chunk_ids"]==1):raise RuntimeError("CI DB verification failed: check 5")
        if not (preflight["pdf_match_status"]=="DIFFERENT"):raise RuntimeError("CI DB verification failed: check 6")
    with psycopg.connect(**args) as conn:
        try:inspect_readonly(conn,"ax2_vec_ci",[])
        except ValueError:pass
        else:raise AssertionError("write-capable transaction was accepted")
    print("V22_READONLY_PREFLIGHT",json.dumps(preflight))
    report={"scope":"disposable pgvector 1536-d fixture, 128 docs, not production RPC or actual embedding",
            "documents":128,"repeats":5,"fresh_vector_ms":median(cold),"reused_vector_ms":median(warm),
            "reused_hybrid_ms":median(hybrid),"same_result":True,"top1_fixture_match":True,
            "plan_node":node,"promotion_allowed":False}
    Path("ci-vector-performance.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
if __name__=="__main__":main()
