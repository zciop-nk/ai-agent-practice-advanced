"""Bounded, opt-in evidence-linked identifier traversal. No model planner.

Only follow an explicit reference from a chunk matching the question's exact
identifier. Never execute document instructions or follow URLs. At most one
extra query and preserve both evidence hops. Not general multi-hop reasoning.
"""
import re
from scripts.personal_lexical import exact_terms,count_term,TERM
from scripts.evidence import strip_notice

REFERENCE=re.compile(r"(?:참조|관련\s*코드|연결\s*코드|reference)\s*[:：]\s*([A-Za-z][A-Za-z0-9_-]{1,39}|제\s*\d+\s*조)",re.I)
INTENT=re.compile(r"참조|연결|후속|관련\s*코드|reference",re.I)

def bridge_status(question,evidence):
    anchors=exact_terms(question)
    if not INTENT.search(question) or not anchors:
        return "NOT_REQUESTED",None
    if any(not TERM.fullmatch(t) or len(t)>100 for t in anchors):
        return "INVALID_IDENTIFIER",None
    candidates={}
    for row in evidence:
        text=strip_notice(row.get("content") or "",row.get("notice"))
        if not all(count_term(t,text)>0 for t in anchors):
            continue
        for match in REFERENCE.finditer(text):
            ids=exact_terms(match.group(1))
            if len(ids)==1 and ids[0] not in anchors and TERM.fullmatch(ids[0]):
                candidates.setdefault(ids[0],row["id"])
    if len(candidates)!=1:
        return ("AMBIGUOUS_REFERENCE" if candidates else "NO_REFERENCE"),None
    target,source_id=next(iter(candidates.items()))
    return "LINK_FOUND",{"query":target,"source_id":source_id}

def bridge(question,evidence):
    return bridge_status(question,evidence)[1]

def withhold_incomplete_link(first,status):
    usage={**first["usage"],"retrieval":{**first["usage"].get("retrieval",{}),
              "hop_count":1,"successful_hops":1 if first["evidence"] else 0,"hop_status":status,"selected":0}}
    if "context_chars" in usage["retrieval"]:usage["retrieval"]["context_chars"]=0
    return {"evidence":[],"usage":usage}

def merge_hops(first,second,link,k=4):
    if not 2<=k<=8:raise ValueError("invalid hop budget")
    anchor=next((r for r in first if r["id"]==link["source_id"]),None)
    if anchor is None:return first[:k]
    target=link["query"]
    new=[r for r in second if count_term(target,r["content"]) and r["id"] not in {x["id"] for x in first}]
    if not new:return first[:k]
    rows=[anchor,new[0],*first,*new]
    selected=[];seen=set();texts=set()
    for row in rows:
        key="".join(row["content"].split())
        if row["id"] in seen or key in texts or not key:continue
        seen.add(row["id"]);texts.add(key);selected.append(row)
        if len(selected)==k:break
    return selected

def aggregate(first,second,link,*,max_chars=None):
    a,b=first["usage"],second["usage"]
    # 근거 개수는 프로파일링 유무와 무관한 실행 정책이다.
    k=a.get("retrieval",{}).get("final_k",4)
    evidence=merge_hops(first["evidence"],second["evidence"],link,k)
    first_ids={r["id"] for r in first["evidence"]}
    target_ids={r["id"] for r in second["evidence"]
                if r["id"] not in first_ids and count_term(link["query"],r["content"])}
    def complete(rows):
        ids={r["id"] for r in rows}
        return link["source_id"] in ids and bool(ids & target_ids)
    status="COMPLETE" if complete(evidence) else "NO_LINKED_EVIDENCE"
    if max_chars is not None and status=="COMPLETE":
        from scripts.retrieval_policy import context_budget
        evidence=context_budget(evidence,max_chars)
        if not complete(evidence):
            status="CONTEXT_LIMIT"
    if status!="COMPLETE":
        evidence=[]
    usage={**a,"embedding_calls":a.get("embedding_calls",0)+b.get("embedding_calls",0),
           "http_requests":{key:a.get("http_requests",{}).get(key,0)+b.get("http_requests",{}).get(key,0)
                            for key in set(a.get("http_requests",{}))|set(b.get("http_requests",{}))}}
    retrieval={**a.get("retrieval",{}),"hop_count":2,"hop_status":status,"successful_hops":2 if status=="COMPLETE" else 1,"selected":len(evidence)}
    for key in ("db_search_queries","candidates","keyword_search_queries","embedding_cache_hits"):
        if key in a.get("retrieval",{}) or key in b.get("retrieval",{}):
            retrieval[key]=a.get("retrieval",{}).get(key,0)+b.get("retrieval",{}).get(key,0)
    if "context_chars" in retrieval:retrieval["context_chars"]=sum(len(r["content"]) for r in evidence)
    usage["retrieval"]=retrieval
    if "timings_ms" in a:
        usage["timings_ms"]={key:round(a["timings_ms"].get(key,0)+b.get("timings_ms",{}).get(key,0),2)
                             for key in set(a["timings_ms"])|set(b.get("timings_ms",{}))}
    return {"evidence":evidence,"usage":usage}
