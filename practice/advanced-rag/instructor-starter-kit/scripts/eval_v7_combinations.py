
"""합성 자료에서 검색 정책 조합과 정확한 참조 연결을 비교한다. 외부 API 없음."""
import json
from statistics import mean
from time import perf_counter
from agentic.retrieval import LocalHashEmbeddings,LocalSearchBackend
from scripts.personal_lexical import personal_terms,personal_bm25
from scripts.personal_ranking import select_personal
from scripts.query_rewrite import build_queries
from scripts.retrieval_policy import evidence_budget
from scripts.multihop import bridge_status,aggregate,withhold_incomplete_link
from scripts.eval_v5_retrieval import CASES,metrics,fixture_rows
from scripts.eval_v6_challenge import CASES as CHALLENGE,corpus

POLICIES=("vector","full_hybrid","strict_rewrite","adaptive","adaptive_strict","linked_hop")

def search(backend,emb,question,policy,followup=False,*,question_policy=False):
    hybrid=policy!="vector"
    rewrite=policy in ("strict_rewrite","adaptive_strict","linked_hop") and not followup
    strict=policy in ("strict_rewrite","adaptive_strict","linked_hop")
    queries,composite=build_queries(question,rewrite)
    rows=[]
    for i,q in enumerate(queries):
        rows.extend({**d,"query_index":i} for d in backend.search(emb.embed_query(q),[],8,keyword=False))
        if hybrid:
            rows.extend({**d,"query_index":i,"channel":"keyword","rank":j,"similarity":None,"keyword_score":score}
                for j,(score,d) in enumerate(personal_bm25(personal_terms(q),backend.docs)[:8],1))
    k=evidence_budget(queries if composite else queries[:1],policy in ("adaptive","adaptive_strict","linked_hop"),question_policy=question_policy)
    chosen=select_personal(rows,queries,"full_hybrid" if hybrid else "vector",k=k,strict_filter=strict,
                           exact_filter=followup,variants=rewrite and not composite and len(queries)>1)
    return {"evidence":chosen,"usage":{"retrieval":{"final_k":k,"db_search_queries":len(queries),"vector_searches":len(queries),"keyword_searches":len(queries) if hybrid else 0},
                                      "embedding_calls":0,"http_requests":{}}}

def linked_cases():
    rows=[{"id":f"hop:{i}:0","source":"hop.pdf","page":i,"content":text,"material":"synthetic"}
          for i,text in enumerate(["가상 실습 ZX-01 참조: ZX-02","가상 실습 ZX-02 기록 담당은 교육 관리자이다.",
                                   "가상 실습 ZX-03 참조: ZX-04","가상 실습 ZX-05 참조: ZX-06","가상 실습 ZX-05 참조: ZX-07"],1)]
    cases=[("linked","ZX-01 참조 문서", [("hop.pdf",1),("hop.pdf",2)]),
           ("missing_link","ZX-03 참조 문서",[]),
           ("ambiguous_link","ZX-05 참조 문서",[])]
    return rows,cases

def evaluate_set(rows,cases):
    emb=LocalHashEmbeddings();backend=LocalSearchBackend(rows,emb)
    result={}
    for policy in POLICIES:
        items=[]
        for cid,q,gold in cases:
            start=perf_counter()
            got=search(backend,emb,q,policy)
            if policy=="linked_hop":
                status,link=bridge_status(q,got["evidence"])
                if link:
                    got=aggregate(got,search(backend,emb,link["query"],policy,True),link)
                elif status!="NOT_REQUESTED":
                    got=withhold_incomplete_link(got,status)
            ev=got["evidence"]
            k=got["usage"]["retrieval"]["final_k"]
            m=metrics([(x["source"],x["page"]) for x in ev],gold,k=k)
            items.append({"case":cid,"metrics":m,"selected":len(ev),"k":k,"searches":got["usage"]["retrieval"]["db_search_queries"],
                          "vector_searches":got["usage"]["retrieval"].get("vector_searches",0),
                           "keyword_searches":got["usage"]["retrieval"].get("keyword_searches",0),
                           "hop_status":got["usage"]["retrieval"].get("hop_status"),"elapsed_ms":round((perf_counter()-start)*1000,2)})
        positive=[x for x in items if x["metrics"]["hit"] is not None]
        negative=[x for x in items if x["metrics"]["hit"] is None]
        result[policy]={"recall":mean(x["metrics"]["recall"] for x in positive) if positive else None,
                        "negative_return_rate":mean(x["metrics"]["returned_any"] for x in negative) if negative else None,
                        "mean_selected":mean(x["selected"] for x in items),
                        "mean_searches":mean(x["searches"] for x in items),
                         "mean_vector_searches":mean(x["vector_searches"] for x in items),
                         "mean_keyword_searches":mean(x["keyword_searches"] for x in items),
                         "positive_empty_retrieval_rate":mean(x["selected"]==0 for x in positive) if positive else None,
                        "cases":items}
    return result

def evaluate():
    rows,cases=linked_cases()
    return {"mode":"OFFLINE","scope":"합성 개발 비교, 실제 답변·모델 성능 검증 아님","external_calls":0,
            "live_promotion_allowed":False,"sets":{"development":evaluate_set(fixture_rows(),CASES),
                "challenge":evaluate_set(corpus(),CHALLENGE),"linked":evaluate_set(rows,cases)}}
if __name__=="__main__":print(json.dumps(evaluate(),ensure_ascii=False,indent=2))
