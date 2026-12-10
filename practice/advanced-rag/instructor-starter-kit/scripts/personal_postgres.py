"""Personal schema, direct PostgreSQL adapter for Chapter 01 legacy RAG only."""
import math
import os
import re
from contextlib import contextmanager
import psycopg
from psycopg import sql
from psycopg.rows import dict_row

def backend():
    name=(os.getenv("RAG_DB_BACKEND") or "supabase").strip().lower()
    if name not in ("supabase","postgres"):
        raise ValueError("Unknown RAG_DB_BACKEND")
    return name

def config():
    schema=os.environ["DB_SCHEMA"]
    user=os.environ["DB_USER"]
    if not re.fullmatch(r"ax2_[a-z0-9_]+",schema) or user.split(".")[0]!=schema+"_user":
        raise ValueError("Personal schema/account mismatch")
    sslmode=os.environ["DB_SSLMODE"]
    if sslmode not in ("require","verify-ca","verify-full"):
        raise ValueError("TLS required")
    return schema,dict(host=os.environ["DB_HOST"],port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],user=user,password=os.environ["DB_PASSWORD"],
        sslmode=sslmode,connect_timeout=10)

def validate_mode():
    if (os.getenv("RAG_DATA_MODE") or "legacy").strip().lower()!="legacy":
        raise ValueError("Personal PostgreSQL supports legacy data only")
    if (os.getenv("RETRIEVAL_RPC") or "poc_match_chunks").strip()!="poc_match_chunks":
        raise ValueError("Personal PostgreSQL requires poc_match_chunks")
    if (os.getenv("ONLINE_INGEST_MODE") or "off").strip().lower() not in ("off","mock"):
        raise ValueError("Personal PostgreSQL does not support online Supabase ingest")
    if (os.getenv("OPENAI_EMBEDDING_MODEL") or "text-embedding-3-small")!="text-embedding-3-small":
        raise ValueError("Personal table requires approved text-embedding-3-small")

def verify_connection(cur, schema):
    """Fail closed on the same role, owner, RLS and privilege checks in either mode."""
    role = schema+"_user"
    args = (schema+".poc_match_chunks(extensions.vector,integer)", *[schema+".poc_chunks"]*3)
    if os.getenv("RAG_PERSONAL_FAST_PREFLIGHT") == "1":
        cur.execute("""SELECT current_user,t.tableowner,t.rowsecurity,
            has_function_privilege(current_user,%s,'EXECUTE'),
            has_table_privilege(current_user,%s,'SELECT'),
            has_table_privilege(current_user,%s,'INSERT'),
            has_table_privilege(current_user,%s,'UPDATE')
            FROM pg_tables t WHERE schemaname=%s AND tablename='poc_chunks'""",
            (*args,schema))
        row = cur.fetchone()
        if not row or row[0] != role:
            raise ValueError("Connected role/table mismatch")
        if tuple(row[1:3]) != (role,True):
            raise ValueError("Personal table owner/RLS mismatch")
        if not all(row[3:]):
            raise ValueError("Personal table permissions missing")
        return
    cur.execute("SELECT current_user")
    if cur.fetchone()[0]!=role:
        raise ValueError("Connected role mismatch")
    cur.execute("""SELECT t.tableowner,t.rowsecurity
        FROM pg_tables t WHERE schemaname=%s AND tablename='poc_chunks'""",(schema,))
    if cur.fetchone()!=(role,True):
        raise ValueError("Personal table owner/RLS mismatch")
    cur.execute("""SELECT has_function_privilege(current_user,%s,'EXECUTE'),
        has_table_privilege(current_user,%s,'SELECT'),
        has_table_privilege(current_user,%s,'INSERT'),
        has_table_privilege(current_user,%s,'UPDATE')""",args)
    if not all(cur.fetchone()):
        raise ValueError("Personal table permissions missing")

@contextmanager
def connection():
    validate_mode()
    schema,kwargs=config()
    with psycopg.connect(**kwargs) as conn:
        with conn.cursor() as cur:
            cur.execute("SET LOCAL statement_timeout = '15s'")
            verify_connection(cur, schema)
        yield conn,schema

def preflight_on(conn, schema):
    """Count only on a connection already validated by connection()."""
    with conn.cursor() as cur:
        cur.execute(sql.SQL("SELECT count(*) FROM {}.poc_chunks").format(sql.Identifier(schema)))
        return cur.fetchone()[0]

def preflight():
    with connection() as (conn,schema):
        return preflight_on(conn, schema)

def vector_literal(v):
    if len(v)!=1536 or any(isinstance(x,bool) or not isinstance(x,(float,int)) or not math.isfinite(x) for x in v):
        raise ValueError("Invalid 1536-dimensional embedding")
    if not any(v):
        raise ValueError("Zero vector")
    return "["+",".join(str(x) for x in v)+"]"

def store(rows):
    values=[(r["id"],r["source"],r["page"],r["content"],vector_literal(r["embedding"])) for r in rows]
    with connection() as (conn,schema):
        with conn.cursor() as cur:
            cur.executemany(sql.SQL("""INSERT INTO {}.poc_chunks(id,source,page,content,embedding)
                VALUES (%s,%s,%s,%s,%s::extensions.vector)
                ON CONFLICT(id) DO UPDATE SET source=EXCLUDED.source,page=EXCLUDED.page,
                content=EXCLUDED.content,embedding=EXCLUDED.embedding""").format(sql.Identifier(schema)),values)

def _validated_vectors(vectors, k):
    if not 1<=k<=10 or not 1<=len(vectors)<=4:
        raise ValueError("Invalid search bounds")
    return [vector_literal(v) for v in vectors]

def _search_on(conn, schema, vv, k):
    rows=[]
    with conn.cursor(row_factory=dict_row) as cur:
        for i,v in enumerate(vv):
            cur.execute(sql.SQL("SELECT * FROM {}.poc_match_chunks(%s::extensions.vector,%s)").format(sql.Identifier(schema)),(v,k))
            rows.extend({**r,"query_index":i,"rank":j} for j,r in enumerate(cur.fetchall(),1))
    return rows

def search_on(conn, schema, vectors, k=4):
    """Search within an already verified, request-scoped connection."""
    return _search_on(conn, schema, _validated_vectors(vectors,k), k)

def search(vectors,k=4):
    vv=_validated_vectors(vectors,k)
    with connection() as (conn,schema):
        return _search_on(conn,schema,vv,k)
