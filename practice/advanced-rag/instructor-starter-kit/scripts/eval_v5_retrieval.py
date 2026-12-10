"""Offline comparison of personal ranking policies with labeled source/page fixtures.

Uses local hash embeddings and in-memory BM25; does not measure actual PostgreSQL,
OpenAI embeddings, LLM accuracy or real-world safety. No external calls.
"""
import argparse
import json
import math
from pathlib import Path
from statistics import mean
from time import perf_counter

from agentic.retrieval import LocalHashEmbeddings, LocalSearchBackend
from scripts.personal_lexical import personal_terms, personal_bm25
from scripts.personal_ranking import MODES, FULL_MODES, select_personal
from scripts.evidence import CANDIDATES
from rag_quality_v4.planning import plan
from rag_quality_v4.runtime import fixture_rows

# Gold labels are defined separately from runtime and use development fixtures.
CASES=[
    ("ladder-angle","사다리 각도는 몇 도인가요?",[("dev-ladder.pdf",1)]),
    ("ladder-check","사다리 미끄럼 방지 고무 점검 주기는?",[("dev-ladder.pdf",2)]),
    ("hotwork-permit","용접 작업 전 허가서와 가연물은 어떻게 확인하나요?",[("dev-hotwork.pdf",1)]),
    ("fire-watch","화기 작업 후 잔불 감시 시간은?",[("dev-hotwork.pdf",2)]),
    ("lockout","정비 전 개인 자물쇠를 누가 해제하나요?",[("dev-loto.pdf",1)]),
    ("composite","사다리 각도는 몇 도인가요? 화재 감시 시간은 몇 분인가요?",
     [("dev-ladder.pdf",1),("dev-hotwork.pdf",2)]),
    ("noise","소음 구역 보호구 착용 조건은?",[("dev-noise.pdf",1)]),
    ("out-of-scope","오늘 서울 날씨는?",[]),
]

def metrics(ranked, gold, k=4):
    # Top-k chunk budget, then collapse duplicate source/page hits in first-seen order.
    # Precision denominator remains k; duplicate chunks consume retrieval slots.
    ranked=list(dict.fromkeys(ranked[:k]))
    gold=set(gold)
    if not gold:
        return {"returned_any":bool(ranked),"hit":None,"recall":None,
                "precision":None,"mrr":None,"ndcg":None}
    hits=[int(x in gold) for x in ranked]
    dcg=sum(x/math.log2(i+2) for i,x in enumerate(hits))
    idcg=sum(1/math.log2(i+2) for i in range(min(k,len(gold))))
    return {"returned_any":bool(ranked),"hit":int(any(hits)),
            "recall":sum(hits)/len(gold),"precision":sum(hits)/k,
            "mrr":next((1/(i+1) for i,x in enumerate(hits) if x),0.0),
            "ndcg":dcg/idcg}

def evaluate(rows=None, cases=None, *, experimental=False, relevance_options=None):
    rows=fixture_rows() if rows is None else rows
    cases=CASES if cases is None else cases
    if not rows or not cases:
        raise ValueError("Non-empty corpus and labeled cases required")
    emb=LocalHashEmbeddings()
    backend=LocalSearchBackend(rows,emb)
    out={"scope":"offline local-hash development comparison; not LIVE accuracy",
         "external_calls":0,"k":4,"case_count":len(cases),"policies":{},
         "metric_definition":"top-k chunks, deduplicate source/page, precision denominator k; negative retrieval return is not answer abstention"}
    policies=[(mode,False) for mode in MODES]+([("full_hybrid",True)] if experimental else [])
    for mode,extra in policies:
        results=[]
        for cid,q,gold in cases:
            start=perf_counter()
            from scripts.query_rewrite import build_queries
            queries,composite=build_queries(q,extra)
            candidates=[]
            for i,query in enumerate(queries):
                candidates.extend({**row,"query_index":i} for row in backend.search(
                    emb.embed_query(query),[],CANDIDATES,keyword=False))
                if mode in FULL_MODES:
                    # Same lexical term/match semantics as the personal SQL path.
                    candidates.extend({**row,"query_index":i,"channel":"keyword","rank":j,
                                       "keyword_score":score,"similarity":None}
                                      for j,(score,row) in enumerate(
                                          personal_bm25(personal_terms(query),backend.docs)[:CANDIDATES],1))
            ranked=select_personal(candidates,queries,mode,strict_filter=extra,variants=extra and not composite and len(queries)>1,relevance_options=relevance_options)
            pages=[(x["source"],x["page"]) for x in ranked]
            results.append({"case":cid,"metrics":metrics(pages,gold),
                            "selected":len(ranked),"elapsed_ms":round((perf_counter()-start)*1000,3)})
        supported=[x["metrics"] for x in results if x["metrics"]["hit"] is not None]
        negative=[x["metrics"] for x in results if x["metrics"]["hit"] is None]
        out["policies"]["full_hybrid_strict_rewrite" if extra else mode]={"metrics":{key:mean(x[key] for x in supported) if supported else None
                                       for key in ("hit","recall","precision","mrr","ndcg")},
                                "negative_return_rate":mean(x["returned_any"] for x in negative) if negative else None,
                                "cases":results}
    out["promotion_gate"]=promotion_gate(out)
    return out

def promotion_gate(report):
    """Compare to unchanged vector reference on the same labeled cases.
    Candidate regression blocks promotion, not shipping disabled experimental modes.
    """
    policies=report["policies"]
    baseline=policies["vector"]
    result={}
    for mode,item in policies.items():
        if mode=="vector":
            continue
        reasons=[]
        for key in ("hit","recall","mrr","ndcg"):
            a,b=item["metrics"][key],baseline["metrics"][key]
            if a is None or b is None:
                reasons.append("missing_"+key)
            elif a+1e-12<b:
                reasons.append("regressed_"+key)
        a,b=item["negative_return_rate"],baseline["negative_return_rate"]
        if a is None or b is None or a>b:
            reasons.append("negative_return_regression_or_missing")
        result[mode]={"eligible_on_development_fixtures":not reasons,"reasons":reasons,
                      "live_promotion_allowed":False}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    p.add_argument("--experimental",action="store_true")
    a=p.parse_args()
    result=evaluate(experimental=a.experimental)
    report=json.dumps(result,ensure_ascii=False,indent=2)
    if a.report:
        if a.report.suffix.lower()!=".json":
            p.error("report must be a new .json file")
        with a.report.open("x",encoding="utf-8") as dest:
            dest.write(report+"\n")
    print(report)

if __name__=="__main__":
    main()
