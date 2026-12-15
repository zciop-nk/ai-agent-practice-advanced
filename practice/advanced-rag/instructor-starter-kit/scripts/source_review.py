"""Authorized source-text preview only; never upgrade ABSTAIN into an answer."""
from rag_quality_v4.review_candidates import review_window
from rag_quality_v4.support import UNTRUSTED
from scripts.evidence import strip_notice

def review_after_abstention(question,rows):
    if not isinstance(question,str) or not 1<=len(question)<=1000 or UNTRUSTED.search(question):return None
    if not 1<=len(rows)<=8:return None
    ids=[str(r["id"]) for r in rows]
    if len(ids)!=len(set(ids)):return None
    visible=[]
    for row in rows:
        text=row.get("content")
        if not isinstance(text,str) or not text or UNTRUSTED.search(text):continue
        raw=text[:1600]
        visible.append({**row,"content":strip_notice(raw,row.get("notice")),"raw_visible":raw})
    candidate=review_window(question,visible)
    if not candidate:return None
    row=next((r for r in visible if str(r["id"])==candidate["source_id"]),None)
    excerpt=candidate["excerpt"]
    if row is None or not excerpt or len(excerpt)>1000 or excerpt not in row["content"] or excerpt not in row["raw_visible"]:return None
    return {"status":"REVIEW_ONLY","source_id":str(row["id"]),"source":row.get("source"),"page":row.get("page"),"excerpt":excerpt}
