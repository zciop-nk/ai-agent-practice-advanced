
"""Disposable CI PostgreSQL only, never reads dotenv or user DB config."""
import os
import json
from statistics import median
from time import perf_counter
from pathlib import Path
import psycopg
from scripts.personal_parents import migrate_on,replace_on,read_on
def main():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PARENT_CI_DB")!="1":
        raise RuntimeError("disposable CI only")
    args=dict(host="127.0.0.1",port=5432,dbname="parent_ci",user="postgres",password="ci-only-password",connect_timeout=5)
    with psycopg.connect(**args) as conn:
        with conn.cursor() as c:
            c.execute("CREATE ROLE ax2_ci_user LOGIN")
            c.execute("CREATE SCHEMA ax2_ci AUTHORIZATION ax2_ci_user")
            c.execute("SET ROLE ax2_ci_user")
            c.execute("CREATE TABLE ax2_ci.poc_chunks(id text PRIMARY KEY,source text,page integer,content text)")
            c.execute("ALTER TABLE ax2_ci.poc_chunks ENABLE ROW LEVEL SECURITY")
        migrate_on(conn,"ax2_ci")
        migrate_on(conn,"ax2_ci")
        with conn.cursor() as c:
            c.execute("SELECT relrowsecurity FROM pg_class WHERE oid='ax2_ci.poc_parents_v8'::regclass")
            if not (c.fetchone()==(True,)):raise RuntimeError("CI DB verification failed: check 1")
        a={"id":"a"*64+":1:0","source":"fixture","page":1,"content":"a"*800+"b"*200}
        b={"id":"a"*64+":1:800","source":"fixture","page":1,"content":"b"*200+"c"*600}
        with conn.cursor() as c:
            c.executemany("INSERT INTO ax2_ci.poc_chunks VALUES (%s,%s,%s,%s)",[tuple(x[k] for k in ("id","source","page","content")) for x in (a,b)])
        if not (replace_on(conn,"ax2_ci",[a,b])==1):raise RuntimeError("CI DB verification failed: check 2")
        if not (read_on(conn,"ax2_ci",[a["id"]])==[b]):raise RuntimeError("CI DB verification failed: check 3")
        if not (replace_on(conn,"ax2_ci",[a,b])==1):raise RuntimeError("CI DB verification failed: check 4")
        try:
            with conn.transaction():
                replace_on(conn,"ax2_ci",[a])
                raise RuntimeError("rollback fixture")
        except RuntimeError:pass
        if not (read_on(conn,"ax2_ci",[a["id"]])==[b]):raise RuntimeError("CI DB verification failed: check 5")
        with conn.cursor() as c:
            c.execute("DELETE FROM ax2_ci.poc_chunks WHERE id=%s",(b["id"],))
        if not (read_on(conn,"ax2_ci",[a["id"]])==[]):raise RuntimeError("CI DB verification failed: check 6")
    # Run on the disposable service only. Same child IDs; no provider or personal DB.
    def once(conn):
        with conn.cursor() as c:
            c.execute("SET LOCAL ROLE ax2_ci_user")
        return read_on(conn,"ax2_ci",[a["id"]])
    with psycopg.connect(**args) as conn:
        with conn.cursor() as c:
            c.execute("SET ROLE ax2_ci_user")
            c.execute("INSERT INTO ax2_ci.poc_chunks VALUES (%s,%s,%s,%s)",tuple(b[k] for k in ("id","source","page","content")))
        replace_on(conn,"ax2_ci",[a,b])
    cold=[];reused=[]
    for _ in range(5):
        t=perf_counter()
        with psycopg.connect(**args) as conn:
            if not (once(conn)==[b]):raise RuntimeError("CI DB verification failed: check 7")
        cold.append((perf_counter()-t)*1000)
    with psycopg.connect(**args) as conn:
        for _ in range(5):
            t=perf_counter()
            with conn.transaction():
                if not (once(conn)==[b]):raise RuntimeError("CI DB verification failed: check 8")
            reused.append((perf_counter()-t)*1000)
        with conn.cursor() as c:
            c.execute("SET LOCAL ROLE ax2_ci_user")
            c.execute("EXPLAIN (FORMAT JSON) SELECT parent_id FROM ax2_ci.poc_parent_links_v8 WHERE child_id=%s",(a["id"],))
            plan=c.fetchone()[0][0]["Plan"]
    report={"scope":"disposable PostgreSQL parent lookup only; not production vector retrieval, network or LIVE latency",
            "repeats":5,"fresh_connection_ms_median":round(median(cold),3),
            "reused_connection_ms_median":round(median(reused),3),"query_plan_node":plan["Node Type"],
            "same_result":True,"promotion_allowed":False}
    print(json.dumps(report))
    Path("ci-parent-performance.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("CI_PARENT_DB: migration, repeat, links, rollback, delete PASS")
if __name__=="__main__":main()
