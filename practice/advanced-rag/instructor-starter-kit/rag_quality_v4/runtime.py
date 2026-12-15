"""Offline quality workflow: bounded LangGraph, existing hybrid retrieval, no provider calls."""
from __future__ import annotations
import json
import time
from pathlib import Path
from typing import TypedDict
from .planning import plan
from .support import excerpt, verify_extracts
from .chunking import expand_context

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

class State(TypedDict,total=False):
    question:str
    tasks:list
    selected:list
    sources:list
    evidence:list
    usage:dict
    verification:dict
    decision:str
    stages:list
    diagnostics:list

def query(question, rows, *, parents=None, strategy="hybrid", max_chars=6000, retrieval_policy=None, review_candidates=False, review_windows=False):
    from langgraph.graph import StateGraph, START, END
    from langsmith import tracing_context
    from agentic.retrieval import LocalHashEmbeddings, LocalSearchBackend, HybridRetriever, doc_to_candidate, select_final
    if strategy not in {"baseline","hybrid"} or not 1<=max_chars<=12000:
        raise ValueError("invalid strategy or context budget")
    policy=retrieval_policy or {"k":4,"min_similarity":0.22,"min_coverage":0.5}
    if set(policy)!={"k","min_similarity","min_coverage"} or not isinstance(policy["k"],int) or not 1<=policy["k"]<=8 or not all(0<=policy[x]<=1 for x in ("min_similarity","min_coverage")):
        raise ValueError("invalid retrieval policy")
    started=time.perf_counter()

    def planning(s):
        t=time.perf_counter()
        tasks=[p.query for p in plan(s["question"])]
        return {"tasks":tasks,"stages":[{"stage":"plan","ms":round((time.perf_counter()-t)*1000,2),"tasks":len(tasks)}]}

    def search(s):
        t=time.perf_counter()
        emb=LocalHashEmbeddings()
        backend=LocalSearchBackend(rows,emb)
        retriever=HybridRetriever(backend=backend,embeddings=emb,strategy=strategy,k=8)
        selected=[]; candidates=0; chars=0; diagnostics=[]
        per_task=max_chars//len(s["tasks"])
        for task in s["tasks"]:
            ranked=[doc_to_candidate(d) for d in retriever.invoke(task)]
            candidates+=len(ranked)
            chosen=ranked[:policy["k"]] if strategy=="baseline" else select_final([ranked],**policy)
            context=expand_context(chosen,rows,parents,max_chars=per_task) if parents else []
            if not parents:
                remaining=per_task
                for r in chosen:
                    if len(r["content"])<=remaining:
                        context.append(r); remaining-=len(r["content"])
            chars+=sum(len(r["content"]) for r in context)
            selected.append({"query":task,"context":context})
            diagnostics.append({"query":task,"ranked":[{"id":r["id"],"source":r.get("source"),"page":r.get("page"),"similarity":r.get("similarity"),"coverage":r.get("coverage"),"score":r.get("score"),"ranks":r.get("ranks"),"selected":r["id"] in {c["id"] for c in chosen}} for r in ranked],"context_ids":[r["id"] for r in context]})
        return {"selected":selected,"diagnostics":diagnostics,"usage":{"embedding_calls":0,"llm_calls":0,"db_calls":0,"search_calls":len(s["tasks"]),
            "candidate_count":candidates,"context_chars":chars},
            "stages":s["stages"]+[{"stage":"retrieve","ms":round((time.perf_counter()-t)*1000,2),"candidates":candidates}]}

    def extract(s):
        t=time.perf_counter()
        results=[]; sources={}; evidence={}
        for task in s["selected"]:
            matched=None
            for r in task["context"]:
                text=excerpt(task["query"],r)
                if text:
                    matched={"query":task["query"],"status":"SUPPORTED_EXCERPT","excerpt":text,"source_id":r["id"]}
                    sources[r["id"]]={k:r.get(k) for k in ("id","source","page","material","version")} | {"text":r.get("text") or r["content"]}
                    for key in ("selected_child_ids","content_start","content_end","start","end"):
                        if key in r:sources[r["id"]][key]=r[key]
                    evidence[r["id"]]=r
                    break
            item=matched or {"query":task["query"],"status":"NO_MATCH","excerpt":None,"source_id":None}
            if not matched and review_candidates:
                from .review_candidates import review_excerpt,review_window
                candidate=review_excerpt(task["query"],task["context"])
                if candidate is None and review_windows:candidate=review_window(task["query"],task["context"])
                if candidate:
                    row=next((r for r in task["context"] if r["id"]==candidate["source_id"]),None)
                    if row and candidate["excerpt"] in (row.get("text") or row.get("content") or ""):
                        item["review_candidate"]={**candidate,"source":row.get("source"),"page":row.get("page")}
            results.append(item)
        return {"selected":results,"sources":list(sources.values()),"evidence":list(evidence.values()),
                "stages":s["stages"]+[{"stage":"extract","ms":round((time.perf_counter()-t)*1000,2),
                "matched":sum(r["status"]=="SUPPORTED_EXCERPT" for r in results)}]}

    def verify(s):
        t=time.perf_counter()
        supported=[r for r in s["selected"] if r["status"]=="SUPPORTED_EXCERPT"]
        passed=verify_extracts(supported,s["evidence"]) if supported else None
        return {"verification":{"method":"exact_excerpt_and_lexical_match","passed":passed,"semantic_verified":False},
                "stages":s["stages"]+[{"stage":"verify","ms":round((time.perf_counter()-t)*1000,2),"passed":passed}]}

    def finalize(s):
        supported=sum(r["status"]=="SUPPORTED_EXCERPT" for r in s["selected"])
        decision="ABSTAIN" if supported==0 else "PARTIAL" if supported<len(s["tasks"]) else "ANSWER"
        return {"decision":decision}

    def withhold(s):
        return {"selected":[{"query":t,"status":"NO_MATCH","excerpt":None,"source_id":None} for t in s["tasks"]],
                "sources":[],"decision":"ABSTAIN"}

    graph=StateGraph(State)
    for name,node in (("plan",planning),("retrieve",search),("extract",extract),("verify",verify),("finalize",finalize),("withhold",withhold)):
        graph.add_node(name,node)
    graph.add_edge(START,"plan"); graph.add_edge("plan","retrieve"); graph.add_edge("retrieve","extract"); graph.add_edge("extract","verify")
    graph.add_conditional_edges("verify",lambda s:"withhold" if s["verification"]["passed"] is False else "finalize",["withhold","finalize"])
    graph.add_edge("finalize",END); graph.add_edge("withhold",END)
    # Never allow inherited LangSmith tracing settings to transmit local PDF or fixture text.
    with tracing_context(enabled=False):
        result=graph.compile().invoke({"question":question},config={"recursion_limit":12})
    return {"mode":"OFFLINE","decision":result["decision"],"tasks":result["selected"],"sources":result["sources"],
            "verification":result["verification"],"stages":result["stages"],"diagnostics":result["diagnostics"],
            "usage":{**result["usage"],"elapsed_ms":round((time.perf_counter()-started)*1000,2)},
            "strategy":strategy,"retrieval_policy":policy,"limitations":["local hash embeddings","extractive lexical matching, not semantic verification","no live safety judgment"]}
