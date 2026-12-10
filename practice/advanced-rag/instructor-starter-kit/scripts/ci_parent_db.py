
"""Disposable CI PostgreSQL only, never reads dotenv or user DB config."""
import os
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
            assert c.fetchone()==(True,)
        a={"id":"a"*64+":1:0","source":"fixture","page":1,"content":"a"*800+"b"*200}
        b={"id":"a"*64+":1:800","source":"fixture","page":1,"content":"b"*200+"c"*600}
        with conn.cursor() as c:
            c.executemany("INSERT INTO ax2_ci.poc_chunks VALUES (%s,%s,%s,%s)",[tuple(x[k] for k in ("id","source","page","content")) for x in (a,b)])
        assert replace_on(conn,"ax2_ci",[a,b])==1
        assert read_on(conn,"ax2_ci",[a["id"]])==[b]
        assert replace_on(conn,"ax2_ci",[a,b])==1
        try:
            with conn.transaction():
                replace_on(conn,"ax2_ci",[a])
                raise RuntimeError("rollback fixture")
        except RuntimeError:pass
        assert read_on(conn,"ax2_ci",[a["id"]])==[b]
        with conn.cursor() as c:
            c.execute("DELETE FROM ax2_ci.poc_chunks WHERE id=%s",(b["id"],))
        assert read_on(conn,"ax2_ci",[a["id"]])==[]
    print("CI_PARENT_DB: migration, repeat, links, rollback, delete PASS")
if __name__=="__main__":main()
