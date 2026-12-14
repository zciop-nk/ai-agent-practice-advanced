from scripts.verified_answer_cache import AnswerCache
from scripts.multihop import merge_hops
from scripts.adaptive_context_review import vector_gap_review
from scripts.public_context_budget import measure
from scripts.answer_evaluation import fact_present,normalized

def test_failed_or_unknown_budget_never_cached():
    c=AnswerCache()
    base={"answer":"fact","answer_status":"ANSWER","verification_status":"PASSED","cited_source_ids":["a"]}
    for status in ("ACTUAL_EXCEEDS","USAGE_UNKNOWN","ESTIMATE_FITS"):
        c.put(b"x",{**base,"usage":{"answer_policy":{"chat_budget":{"status":status}}}})
        assert c.get(b"x") is None
    c.put(b"x",{**base,"usage":{"answer_policy":{"chat_budget":{"status":"ACTUAL_FITS"}}}})
    assert c.get(b"x")["answer"]=="fact"

def test_merge_excludes_other_revisions_in_first_hop():
    a={"id":"a","document_id":"d","version":"1","content":"VPN-01 참조: VPN-02"}
    stale={"id":"s","document_id":"d","version":"2","content":"다른 버전"}
    target={"id":"b","document_id":"d","version":"1","content":"VPN-02 교육 기록"}
    got=merge_hops([a,stale],[target],{"query":"vpn-02","source_id":"a"})
    assert [r["id"] for r in got]==["a","b"]

def test_gap_only_on_dense_rank_and_simple_query():
    rows=[{"id":str(i),"similarity":s,"content":"교육 관리자 업무"} for i,s in enumerate((.90,.88,.82,.80))]
    assert vector_gap_review("교육 관리자 업무는?",rows)[1]=="DENSE_GAP"
    assert len(vector_gap_review("교육 관리자 업무 비교",rows)[0])==4
    assert len(vector_gap_review("교육 관리자 업무는?",list(reversed(rows)))[0])==4

def test_public_token_budget_tracks_gold_and_fit_separately():
    r=[{"id":"a","source":"f","page":1,"content":"서울"}]
    got=measure("수도는?",r,"f",["서울"],lambda s:100)
    assert all(x["fit_and_gold"] for x in got.values())
    got=measure("수도는?",r,"other",["서울"],lambda s:100)
    assert all(x["estimated_fit"] and not x["fit_and_gold"] for x in got.values())

def test_numeric_rubric_preserves_unicode_minus():
    assert not fact_present("5도",normalized("−5도"))
    assert fact_present("−5도",normalized("-5도"))
