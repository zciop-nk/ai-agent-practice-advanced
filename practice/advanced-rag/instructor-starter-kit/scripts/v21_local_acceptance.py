"""Local release preflight. No model API, no DB writes, no secret output."""
import argparse, hashlib, json, os, sys
from pathlib import Path
from scripts.pdf_engine import prepare
from scripts.safe_output import check_output_path
from rag_quality_v4.layout import pdf_line_regions,native_ruling_lines,native_image_regions,layout_details

def inspect_pdf(path):
    p=prepare(path,strategy="auto",expected="ko",allow_warn=False,parent_context=True)
    report={"sha256":p.sha256,"status":p.status,"code":p.code,"reason":p.reason,
            "parser":p.parser,"pages":p.page_count,"chunks":len(p.rows),
            "unique_ids":len(set(p.chunk_ids))==len(p.chunk_ids),
            "parent_links":sum(map(len,(p.parent_manifest or {}).values())),
            "layout":[]}
    if p.code==0:
        regions=pdf_line_regions(path);lines=native_ruling_lines(path);images=native_image_regions(path)
        for page in regions:
            i=page["page"];d=layout_details(page,lines[i],images[i])
            report["layout"].append({"page":i,"regions":len(page["regions"]),
                "rulings":len(lines[i]),"images":len(images[i]),
                "table_candidates":len(d["table_cells"]),
                "merged_cell_candidates":len((d["merged_cell_candidate"] or {}).get("cells",[])),
                "caption_candidates":len(d["image_caption_candidates"])})
    return report,p.rows if p.code==0 else []

def read_personal(env_file, expected_rows):
    from dotenv import dotenv_values
    from scripts.personal_postgres import config,validate_mode,verify_connection
    import psycopg
    from psycopg import sql
    # Explicit file only; never inherit an accidental alternate database target.
    values=dotenv_values(env_file,interpolate=False)
    required=("DB_SCHEMA","DB_USER","DB_HOST","DB_PORT","DB_NAME","DB_PASSWORD","DB_SSLMODE")
    if not all(values.get(k) and "${" not in values[k] for k in required):raise ValueError("missing personal config")
    saved=os.environ.copy()
    try:
        os.environ.update({k:str(values[k]) for k in required})
        for k,v in {"RAG_DATA_MODE":"legacy","RETRIEVAL_RPC":"poc_match_chunks","ONLINE_INGEST_MODE":"off","OPENAI_EMBEDDING_MODEL":"text-embedding-3-small","RAG_PERSONAL_FAST_PREFLIGHT":"0"}.items():
            if k in values and k!="RAG_PERSONAL_FAST_PREFLIGHT":os.environ[k]=str(values[k] or v)
            else:os.environ[k]=v
        validate_mode()
        schema,kwargs=config()
        with psycopg.connect(**kwargs) as conn:
            conn.read_only=True
            return inspect_readonly(conn,schema,expected_rows)
    finally:
        os.environ.clear();os.environ.update(saved)

def inspect_readonly(conn,schema,expected_rows):
    from scripts.personal_postgres import verify_connection
    from psycopg import sql
    with conn.cursor() as cur:
        cur.execute("SHOW transaction_read_only")
        if cur.fetchone()[0]!="on":raise ValueError("not read only")
        cur.execute("SET LOCAL statement_timeout = '15s'")
        verify_connection(cur,schema)
        cur.execute(sql.SQL("SELECT count(*) FROM {}.poc_chunks").format(sql.Identifier(schema)))
        count=cur.fetchone()[0]
        by_id={}
        for row in expected_rows:
            key=row["id"]
            if key in by_id and (row["page"],row["content"])!=(by_id[key]["page"],by_id[key]["content"]):
                raise ValueError("conflicting expected chunk")
            by_id[key]=row
        cur.execute(sql.SQL("SELECT id,source,page,content FROM {}.poc_chunks WHERE id=ANY(%s)").format(sql.Identifier(schema)),(list(by_id),))
        rows=cur.fetchall()
        equal=sum(page==by_id[cid]["page"] and content==by_id[cid]["content"] for cid,source,page,content in rows)
        cur.execute("SELECT count(*) FROM pg_tables WHERE schemaname=%s AND tablename IN ('poc_parents_v8','poc_parent_links_v8')",(schema,))
        parent_count=cur.fetchone()[0]
        return {"status":"PASS","read_only":True,"registered_chunks":count,
                "expected_pdf_chunk_ids":len(by_id),"matched_pdf_chunk_ids":len(rows),
                "exact_content_page_matches":equal,"missing_pdf_chunk_ids":len(by_id)-len(rows),
                "content_page_mismatches":len(rows)-equal,
                "pdf_match_status":"NOT_EVALUATED" if not by_id else "EXACT" if equal==len(by_id) else "DIFFERENT",
                "parent_tables_present":parent_count,"parent_migration_performed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",type=Path,action="append",required=True)
    p.add_argument("--env-file",type=Path)
    p.add_argument("--read-personal-db",action="store_true")
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    if len(a.pdf)>4 or (a.read_personal_db and not a.env_file):p.error("1..4 PDFs and explicit env file for DB")
    if a.report.suffix.lower()!=".json" or a.report.exists():p.error("new JSON report only")
    check_output_path(a.report,[*a.pdf,a.env_file])
    report={"scope":"local parse and optional read-only DB; no semantic answer or provider measurements",
            "model_calls":0,"db_writes":0,"pdfs":[],"db":{"status":"NOT_REQUESTED"}}
    rows=[];failed=False
    for path in a.pdf:
        try:
            result,got=inspect_pdf(path);report["pdfs"].append(result);rows.extend(got)
            failed|=result["code"]!=0
        except Exception as e:
            report["pdfs"].append({"status":"ERROR","error_type":type(e).__name__});failed=True
    if a.read_personal_db:
        try:
            report["db"]=read_personal(a.env_file,rows)
            failed|=report["db"].get("pdf_match_status")!="EXACT"
        except Exception as e:
            report["db"]={"status":"ERROR","error_type":type(e).__name__};failed=True
    # A match is evidence of the stored text, not proof of ground-truth layout.
    report["preflight_status"]="HOLD" if failed else "PASS"
    report["live_status"]="HOLD_SEPARATE_APPROVAL"
    with a.report.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return int(failed)
if __name__=="__main__":raise SystemExit(main())
