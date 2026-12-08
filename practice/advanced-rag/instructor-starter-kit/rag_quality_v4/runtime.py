"""Offline quality runtime using existing vector/BM25/RRF/rerank implementation."""
from __future__ import annotations
import json
import time
from pathlib import Path
from .planning import plan
from .support import excerpt, verify_extracts, UNTRUSTED
from .chunking import expand_parents

def fixture_rows():
    path=Path(__file__).resolve().parents[1]/"agentic"/"fixtures"/"dev_corpus.json"
    rows=json.loads(path.read_text(encoding="utf-8"))["chunks"]
    return [r for r in rows if r.get("material")=="synthetic"]

def catalog(rows):
    docs={}
    for r in rows:
        key=r.get("document_id") or r["source"]
        d=docs.setdefault(key,{"id":key,"source":r["source"],"material":r.get("material"),"pages":set(),"chunks":0})
        d["pages"].add(r["page"])
        d["chunks"]+=1
    return [{**d,"pages":sorted(d["pages"])} for d in docs.values()]

def query(question, rows, *, parents=None, strategy="hybrid", max_chars=6000):
    from agentic.retrieval import LocalHashEmbeddings, LocalSearchBackend, HybridRetriever, doc_to_candidate, select_final
    if strategy not in {"baseline","hybrid"} or not 1<=max_chars<=12000:
        raise ValueError("invalid strategy or context budget")
    started=time.perf_counter()
    tasks=plan(question)
    emb=LocalHashEmbeddings()
    backend=LocalSearchBackend(rows,emb)
    retriever=HybridRetriever(backend=backend,embeddings=emb,strategy=strategy,k=8)
    results=[]; sources={}; used_context={}; searches=0; candidates=0; chars=0
    # A separate, deterministic context allocation per task prevents one task starving all others.
    per_task=max_chars//len(tasks)
    for task in tasks:
        ranked=[doc_to_candidate(d) for d in retriever.invoke(task.query)]
        searches+=1; candidates+=len(ranked)
        chosen=ranked[:4] if strategy=="baseline" else select_final([ranked])
        context=expand_parents(chosen,rows,parents,max_chars=per_task) if parents else []
        if not parents:
            remaining=per_task
            for r in chosen:
                if len(r["content"])<=remaining:
                    context.append(r); remaining-=len(r["content"])
        chars+=sum(len(r["content"]) for r in context)
        # No answer is produced just because a chunk ranks highly.
        matched=None
        for r in context:
            text=excerpt(task.query,r)
            if text:
                matched={"query":task.query,"status":"SUPPORTED_EXCERPT","excerpt":text,"source_id":r["id"]}
                sources[r["id"]]={k:r.get(k) for k in ("id","source","page","material","version")}
                used_context[r["id"]]=r
                break
        results.append(matched or {"query":task.query,"status":"NO_MATCH","excerpt":None,"source_id":None})
    supported=[r for r in results if r["status"]=="SUPPORTED_EXCERPT"]
    verified=verify_extracts(supported,list(used_context.values()))
    if not verified:
        supported=[]; sources={}; results=[{"query":t.query,"status":"NO_MATCH","excerpt":None,"source_id":None} for t in tasks]
    decision="ABSTAIN" if not supported else "PARTIAL" if len(supported)<len(tasks) else "ANSWER"
    return {"mode":"OFFLINE","decision":decision,"tasks":results,"sources":list(sources.values()),
            "verification":{"method":"exact_excerpt_and_lexical_match","passed":verified,"semantic_verified":False},
            "usage":{"embedding_calls":0,"llm_calls":0,"db_calls":0,"search_calls":searches,
                     "candidate_count":candidates,"context_chars":chars,"elapsed_ms":round((time.perf_counter()-started)*1000,2)},
            "strategy":strategy,"limitations":["local hash embeddings","extractive lexical matching, not semantic verification","no live safety judgment"]}
