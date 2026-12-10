"""개인 스키마 전용 부모 레코드. 기존 자식 ID와 임베딩은 보존한다."""
import hashlib
import re
from psycopg import sql
from psycopg.rows import dict_row
from scripts.neighbor_context import ID,compatible,overlap,adjacent_ids

def make_parents(rows):
    by_id={r["id"]:r for r in rows}
    if len(by_id)!=len(rows) or len(rows)>20000:raise ValueError("invalid child set")
    parents=[];links=[]
    for r in rows:
        m=ID.fullmatch(r["id"])
        if not m or int(m[2])!=r["page"]:raise ValueError("invalid child identity")
        for cid in adjacent_ids(r):
            other=by_id.get(cid)
            if not other or int(cid.rsplit(":",1)[-1])<=int(m[3]) or not compatible(r,other):continue
            n=overlap(r["content"],other["content"])
            content=r["content"]+other["content"][n:]
            if len(content)>2000:continue
            pid=hashlib.sha256((r["id"]+"\0"+cid+"\0"+content).encode()).hexdigest()
            parents.append((pid,m[1],r["source"],r["page"],content))
            links.extend([(pid,r["id"]),(pid,cid)])
    return parents,links

def verify_scope(cur,schema):
    if not re.fullmatch(r"ax2_[a-z0-9_]+",schema):raise ValueError("personal schema required")
    cur.execute("SELECT current_user::text, n.nspowner::regrole::text FROM pg_namespace n WHERE n.nspname=%s",(schema,))
    row=cur.fetchone()
    if row!=(schema+"_user",schema+"_user"):raise ValueError("schema owner mismatch")
    cur.execute("SELECT tableowner,rowsecurity FROM pg_tables WHERE schemaname=%s AND tablename='poc_chunks'",(schema,))
    if cur.fetchone()!=(schema+"_user",True):raise ValueError("child owner/RLS mismatch")

def verify_tables(cur,schema):
    cur.execute("SELECT tablename,tableowner,rowsecurity FROM pg_tables WHERE schemaname=%s AND tablename IN ('poc_parents_v8','poc_parent_links_v8') ORDER BY tablename",(schema,))
    if cur.fetchall()!=[("poc_parent_links_v8",schema+"_user",True),("poc_parents_v8",schema+"_user",True)]:
        raise ValueError("parent migration missing or unsafe")

def migrate_on(conn,schema):
    """Explicit migration only. No DROP, no changes to existing schema objects."""
    ident=sql.Identifier(schema)
    with conn.cursor() as cur:
        verify_scope(cur,schema)
        cur.execute(sql.SQL("""CREATE TABLE IF NOT EXISTS {}.poc_parents_v8(
          id text PRIMARY KEY, digest text NOT NULL, source text NOT NULL, page integer NOT NULL CHECK(page>0),
          content text NOT NULL CHECK(char_length(content) BETWEEN 1 AND 2000),
          CHECK(id ~ '^[0-9a-f]{{64}}$'), CHECK(digest ~ '^[0-9a-f]{{64}}$'))""").format(ident))
        cur.execute(sql.SQL("""CREATE TABLE IF NOT EXISTS {}.poc_parent_links_v8(
          parent_id text NOT NULL REFERENCES {}.poc_parents_v8(id) ON DELETE CASCADE,
          child_id text NOT NULL REFERENCES {}.poc_chunks(id) ON DELETE CASCADE,
          PRIMARY KEY(parent_id,child_id))""").format(ident,ident,ident))
        cur.execute(sql.SQL("CREATE INDEX IF NOT EXISTS poc_parent_links_v8_child_idx ON {}.poc_parent_links_v8(child_id)").format(ident))
        for t in ("poc_parents_v8","poc_parent_links_v8"):
            table=sql.Identifier(schema,t)
            cur.execute(sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(table))
            cur.execute(sql.SQL("REVOKE ALL ON {} FROM PUBLIC").format(table))
        verify_tables(cur,schema)

def replace_on(conn,schema,rows):
    """Same transaction as child writes. Replace only parents of this document hash."""
    parents,links=make_parents(rows)
    digests={ID.fullmatch(r["id"])[1] for r in rows}
    if len(digests)!=1:raise ValueError("single document required")
    ident=sql.Identifier(schema)
    with conn.cursor() as cur:
        verify_tables(cur,schema)
        cur.execute(sql.SQL("DELETE FROM {}.poc_parents_v8 WHERE digest=%s").format(ident),(next(iter(digests)),))
        if parents:
            cur.executemany(sql.SQL("INSERT INTO {}.poc_parents_v8(id,digest,source,page,content) VALUES (%s,%s,%s,%s,%s)").format(ident),parents)
            cur.executemany(sql.SQL("INSERT INTO {}.poc_parent_links_v8(parent_id,child_id) VALUES (%s,%s)").format(ident),links)
    return len(parents)

def read_on(conn,schema,ids):
    if not 1<=len(ids)<=8 or any(not ID.fullmatch(i) for i in ids):raise ValueError("invalid child IDs")
    ident=sql.Identifier(schema)
    with conn.cursor() as cur:verify_tables(cur,schema)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql.SQL("""SELECT DISTINCT c.id,c.source,c.page,c.content
          FROM {}.poc_parent_links_v8 l JOIN {}.poc_parent_links_v8 peer ON peer.parent_id=l.parent_id
          JOIN {}.poc_chunks c ON c.id=peer.child_id
          WHERE l.child_id=ANY(%s) AND NOT(c.id=ANY(%s))
          ORDER BY c.id LIMIT 16""").format(ident,ident,ident),(ids,ids))
        return cur.fetchall()

def main():
    import argparse
    from dotenv import load_dotenv
    from scripts.personal_postgres import connection
    p=argparse.ArgumentParser(description="개인 스키마 부모 테이블 생성")
    p.add_argument("--apply-personal",action="store_true")
    a=p.parse_args()
    if not a.apply_personal:
        print("PLAN_ONLY: poc_parents_v8 / poc_parent_links_v8; no connection")
        return
    load_dotenv()
    with connection() as (conn,schema):migrate_on(conn,schema)
    print("PERSONAL_PARENT_MIGRATION_OK")
if __name__=="__main__":main()
