
from scripts.query_rewrite import build_queries,rewrite
from scripts.personal_ranking import select_personal
from scripts.eval_v5_retrieval import evaluate

def row(id,content,rank=1,q=0,sim=.1):
    return {"id":id,"source":"fixture.pdf","page":rank,"rank":rank,"query_index":q,"content":content,"similarity":sim}

def test_rewrite_retains_code_condition_and_negation():
    q="혹시 VPN-01 10도 이하 사용하지 않는 조건 알려 주세요"
    assert rewrite(q)=="VPN-01 10도 이하 사용하지 않는 조건"
    queries,composite=build_queries(q,True)
    assert queries[0]==q and len(queries)==2 and not composite
    assert build_queries(q,False)==([q],False)

def test_variants_do_not_override_adaptive_question_parts():
    rows=[row("a","one",1,0),row("b","two",2,0),row("b","two",1,1)]
    got=select_personal(rows,["q","q2"],"vector",variants=True)
    assert [r["id"] for r in got]==["b","a"]

def test_strict_filter_missing_exact_code_and_no_terms():
    rows=[row("a","VPN-02 점검"),row("b","VPN-01 점검",2)]
    assert [r["id"] for r in select_personal(rows,["VPN-01"],strict_filter=True)]==["b"]
    assert select_personal(rows,["VPN-03"],strict_filter=True)==[]
    assert select_personal(rows,["?"],strict_filter=True)==[]

def test_experimental_evaluation_keeps_default_policies():
    base=evaluate()
    candidate=evaluate(experimental=True)
    assert set(candidate["policies"])==set(base["policies"])|{"full_hybrid_strict_rewrite"}
    assert not candidate["promotion_gate"]["full_hybrid_strict_rewrite"]["live_promotion_allowed"]
