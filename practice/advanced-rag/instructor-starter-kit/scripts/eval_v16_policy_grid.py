"""Bounded offline policy and chunking grid. No provider, personal DB or auto promotion."""
import json
from statistics import mean,median
from time import perf_counter
from pathlib import Path
from agentic.retrieval import LocalHashEmbeddings,LocalSearchBackend
from scripts.personal_lexical import personal_terms,personal_bm25,exact_terms
from scripts.personal_ranking import select_personal
from scripts.query_rewrite import build_queries
from scripts.answer_budget import classify
from scripts.eval_v5_retrieval import CASES,fixture_rows,metrics
from scripts.eval_v6_challenge import CASES as CHALLENGE,corpus
from rag_quality_v4.chunking import STRATEGIES,build_chunks,coverage_report,expand_parents_balanced

def retrieve(backend,emb,q,mode,k,rewrite=False,*,reranker=None):
    queries,composite=build_queries(q,rewrite)
    selected_mode=("keyword" if exact_terms(q) and not composite else "hybrid") if mode=="adaptive" else mode
    rows=[];vectors=keywords=0
    for i,query in enumerate(queries):
        if selected_mode!="keyword":
            vectors+=1
            rows.extend({**d,"query_index":i} for d in backend.search(emb.embed_query(query),[],8,keyword=False))
        if selected_mode!="vector":
            keywords+=1
            rows.extend({**d,"query_index":i,"channel":"keyword","rank":j,"similarity":None,"keyword_score":score}
                        for j,(score,d) in enumerate(personal_bm25(personal_terms(query),backend.docs)[:8],1))
    chosen=select_personal(rows,queries,"vector" if selected_mode=="vector" else "full_hybrid",k=k,
            strict_filter=True,variants=rewrite and not composite and len(queries)>1,reranker=reranker)
    return chosen,vectors,keywords

def grid(rows,cases):
    emb=LocalHashEmbeddings();backend=LocalSearchBackend(rows,emb)
    report={}
    for mode in ("vector","keyword","hybrid","adaptive"):
        for k in (2,4,6,8):
            for rewrite in (False,True):
                values=[]
                for cid,q,gold in cases:
                    times=[]
                    for _ in range(3):
                        t=perf_counter();chosen,vectors,keywords=retrieve(backend,emb,q,mode,k,rewrite)
                        times.append((perf_counter()-t)*1000)
                    m=metrics([(x["source"],x["page"]) for x in chosen],gold,k=k)
                    values.append({"case":cid,"kind":classify(q),"recall":m["recall"],"mrr":m["mrr"],
                        "negative":not gold,"returned":bool(chosen),"all_gold":m["recall"]==1 if gold else None,
                        "chars":sum(len(x["content"]) for x in chosen),"vector_searches":vectors,"keyword_searches":keywords,
                        "median_ms":median(times),"spread_ms":max(times)-min(times)})
                pos=[x for x in values if not x["negative"]];neg=[x for x in values if x["negative"]]
                report[f"{mode}:k{k}:rewrite{int(rewrite)}"]={"recall":mean(x["recall"] for x in pos),
                    "all_gold_rate":mean(x["all_gold"] for x in pos),"mrr":mean(x["mrr"] for x in pos),
                    "negative_return_rate":mean(x["returned"] for x in neg),"mean_chars":mean(x["chars"] for x in values),
                    "mean_vector_searches":mean(x["vector_searches"] for x in values),"mean_keyword_searches":mean(x["keyword_searches"] for x in values),
                    "mean_median_ms":mean(x["median_ms"] for x in values),"items":values}
    baseline=report["hybrid:k4:rewrite0"]
    for key,value in report.items():
        value["fixture_gate"]=all(value[k]>=baseline[k]-1e-12 for k in ("recall","all_gold_rate","mrr")) and value["negative_return_rate"]<=baseline["negative_return_rate"]
        value["promotion_allowed"]=False
    return report

def chunk_grid():
    # Independently authored exact source strings and facts; not a natural document benchmark.
    facts=["청색 기록표 확인 요일은 수요일이다.","적색 기록표 보관 위치는 동쪽 서랍이다.","교육 기록 담당은 교육 관리자이다."]
    filler="가상 교육 자료의 별도 설명이다. "*20
    pages=[(i,filler[:137]+f+" "+filler[137:]) for i,f in enumerate(facts,1)]
    queries=["청색 기록표 확인 요일은?","적색 기록표 보관 위치는?","교육 기록 담당은?"]
    emb=LocalHashEmbeddings();report={}
    for strategy in STRATEGIES:
        for size in (128,256,512):
            for overlap in (0,size//4):
                t=perf_counter();rows,parents=build_chunks(pages,"fixture","chunk-fixture.pdf",size=size,overlap=overlap,strategy=strategy)
                build_ms=(perf_counter()-t)*1000
                coverage=coverage_report(rows,pages)
                if not (all(x["aligned"] and x["coverage"]==1 for x in coverage)):raise AssertionError("scripts/eval_v16_policy_grid.py:73 check failed")
                backend=LocalSearchBackend(rows,emb);hits=[];expanded_hits=[];chars=[]
                for q,f in zip(queries,facts):
                    selected,_,_=retrieve(backend,emb,q,"hybrid",4)
                    hits.append(any(f in x["content"] for x in selected))
                    expanded=expand_parents_balanced(selected,rows,parents,max_chars=6000) if parents else selected
                    expanded_hits.append(any(f in x["content"] for x in expanded))
                    chars.append(sum(len(x["content"]) for x in expanded))
                report[f"{strategy}:{size}:{overlap}"]={"chunks":len(rows),"parents":len(parents),"build_ms":build_ms,
                    "exact_fact_hit_rate":mean(hits),"expanded_fact_hit_rate":mean(expanded_hits),"mean_context_chars":mean(chars),
                    "coverage":min(x["coverage"] for x in coverage),"promotion_allowed":False}
    return report

def main():
    report={"scope":"synthetic labeled source/page and exact-span fixture; local hash/BM25 only; no LIVE accuracy",
        "development":grid(fixture_rows(),CASES),"challenge":grid(corpus(),CHALLENGE),"chunking":chunk_grid(),"external_calls":0,"promotion_allowed":False}
    Path("v16-policy-grid.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:{p:{a:b for a,b in v.items() if a!="items"} for p,v in report[k].items()} for k in ("development","challenge","chunking")},ensure_ascii=False))
if __name__=="__main__":main()
