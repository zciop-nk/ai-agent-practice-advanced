
from scripts.multihop import bridge,merge_hops,aggregate
from scripts.eval_relevance_sweep import sweep
from api import index

def row(id,content):
    return {"id":id,"source":"fixture.pdf","page":1,"content":content,"similarity":.8}

def test_explicit_reference_only_and_ambiguous_stop():
    first=[row("a","VPN-01의 참조: VPN-02"),row("noise","참조: VPN-03")]
    assert bridge("VPN-01 참조 문서",first)=={"query":"vpn-02","source_id":"a"}
    assert bridge("VPN-01 점검",first) is None
    assert bridge("VPN-01 참조",first+[row("b","VPN-01 참조: VPN-03")]) is None

def test_hop_preserves_both_sources_and_counts(monkeypatch):
    first={"evidence":[row("a","VPN-01 참조: VPN-02")],"usage":{"embedding_calls":1,"llm_calls":0,
            "http_requests":{"embedding":1},"retrieval":{"db_search_queries":1}}}
    second={"evidence":[row("b","VPN-02 결과"),row("noise","VPN-03")],"usage":{"embedding_calls":1,
            "http_requests":{"embedding":1},"retrieval":{"db_search_queries":1}}}
    calls=[]
    def fake(s,followup=False):
        calls.append((s["question"],followup))
        return second if followup else first
    monkeypatch.setattr(index,"_retrieve_personal_once",fake)
    monkeypatch.setenv("RAG_PERSONAL_MULTIHOP","1")
    got=index.retrieve_personal({"question":"VPN-01 참조 문서","live":True})
    assert calls==[("VPN-01 참조 문서",False),("vpn-02",True)]
    assert [x["id"] for x in got["evidence"]]==["a","b"]
    assert got["usage"]["embedding_calls"]==2
    assert got["usage"]["http_requests"]["embedding"]==2
    assert got["usage"]["retrieval"]["db_search_queries"]==2

def test_threshold_sweep_not_auto_promoted():
    r=sweep()
    assert len(r["results"])==9
    assert all(not x["promotion_gate"]["live_promotion_allowed"] for x in r["results"])

def test_multihop_respects_exact_budget_without_profiling():
    link={"query":"vpn-02","source_id":"a"}
    first={"evidence":[row("a","VPN-01 참조: VPN-02"),row("extra","기타 근거")],
           "usage":{"embedding_calls":1,"retrieval":{"final_k":2}}}
    second={"evidence":[row("b","VPN-02 결과"),row("c","VPN-02 다른 근거")],
            "usage":{"embedding_calls":1}}
    plain=aggregate(first,second,link)
    profiled=aggregate({**first,"usage":{**first["usage"],"timings_ms":{"embedding":1}}},second,link)
    assert [x["id"] for x in plain["evidence"]]==["a","b"]
    assert plain["evidence"]==profiled["evidence"]
    assert plain["usage"]["retrieval"]["final_k"]==2
