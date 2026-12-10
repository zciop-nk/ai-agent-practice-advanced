
import pytest
from scripts.retrieval_policy import exact_match_required,configured_relevance
from scripts.multihop import aggregate
from scripts.grounding_policy import check_nli,GroundingExecutionError

def row(id,text):
    return {"id":id,"content":text}

def test_all_explicit_ids_required_for_one_subquery():
    rows=[row("a","VPN-01"),row("b","VPN-02"),row("c","VPN-01 VPN-02")]
    assert exact_match_required(rows,"VPN-01 VPN-02")==rows[2:]
    assert exact_match_required(rows,"VPN-01 VPN-03")==[]

def test_broken_hop_never_released():
    a={"evidence":[row("a","VPN-01 참조: VPN-02")],"usage":{"retrieval":{"final_k":2}}}
    link={"source_id":"a","query":"vpn-02"}
    result=aggregate(a,{"evidence":[row("b","VPN-03")],"usage":{}},link)
    assert not result["evidence"]
    assert result["usage"]["retrieval"]["hop_status"]=="NO_LINKED_EVIDENCE"
    result=aggregate(a,{"evidence":[row("b","VPN-02 "+"x"*100)],"usage":{}},link,max_chars=30)
    assert not result["evidence"]
    assert result["usage"]["retrieval"]["hop_status"]=="CONTEXT_LIMIT"

def test_explicit_threshold_configuration():
    assert configured_relevance({})=={"min_terms":2,"min_similarity":.55}
    assert configured_relevance({"RAG_PERSONAL_MIN_TERMS":"3","RAG_PERSONAL_MIN_SIMILARITY":".65"})=={"min_terms":3,"min_similarity":.65}
    for bad in ("nan","-1","1.2"):
        with pytest.raises(ValueError):configured_relevance({"RAG_PERSONAL_MIN_SIMILARITY":bad})

def test_model_failure_not_grounding_rejection():
    with pytest.raises(GroundingExecutionError):
        check_nli("점검한다. [출처: a]",[row("a","점검한다.")],lambda pairs:[])
