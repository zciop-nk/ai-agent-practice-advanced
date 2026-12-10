
import pytest
from scripts.retrieval_policy import evidence_budget, exact_match_required, rerank_candidates, context_budget
from scripts.personal_ranking import select_personal
from scripts.grounding_policy import check_extractive
from unittest.mock import Mock

def row(id,content,rank=1,q=0):
    return {"id":id,"source":"fixture.pdf","page":rank,"rank":rank,"query_index":q,
            "content":content,"similarity":.5}

def test_adaptive_k_bounded_and_default_unchanged():
    assert evidence_budget(["VPN-01"],False)==4
    assert evidence_budget(["VPN-01"],True)==2
    assert evidence_budget(["a and b","a","b"],True)==6
    assert evidence_budget(["general"],True)==4

def test_exact_filter_and_rerank():
    rows=[row("a","VPN-02"),row("b","VPN-01",2),row("c","VPN-01 more",3)]
    scorer=Mock(return_value=[.2,.8])
    got=select_personal(rows,["VPN-01"],"vector",k=2,reranker=scorer,exact_filter=True)
    assert [d["id"] for d in got]==["c","b"]
    assert scorer.call_args.args[0]==[("VPN-01","VPN-01"),("VPN-01","VPN-01 more")]

def test_reranker_invalid_output_rejected():
    for output in ([float("nan")],[]):
        with pytest.raises(ValueError):
            rerank_candidates([row("a","text")],"q",lambda pairs:output)

def test_context_budget_preserves_full_text_and_ids():
    rows=[row("a","x"*20),row("b","safe",2),row("c","next",3)]
    assert context_budget(rows,8)==rows[1:]

def test_extractive_requires_actual_cited_text():
    e=[{"id":"a","content":"점검을 실시한다."},{"id":"b","content":"작업을 중지한다."}]
    check_extractive("- 점검을 실시한다. [출처: a]",e)
    with pytest.raises(ValueError):
        check_extractive("작업을 중지한다. [출처: a]",e)

def test_local_checkpoint_not_downloaded(tmp_path):
    from scripts.local_pair_model import load_cross_encoder
    with pytest.raises(ValueError,match="local cross-encoder"):
        load_cross_encoder(str(tmp_path/"not-downloaded"))

def test_exact_filter_invalid_code_does_not_raise_or_match_wrong_code():
    from scripts.retrieval_policy import exact_match_required
    assert exact_match_required([row("a","VPN-01")],"VPN-01-")==[]

def test_nli_requires_entailment_without_conflicting_cited_source():
    from scripts.grounding_policy import check_nli
    e=[{"id":"a","content":"점검을 실시한다."},{"id":"b","content":"점검하지 않는다."}]
    good={"entailment":.95,"neutral":.03,"contradiction":.02}
    bad={"entailment":.02,"neutral":.03,"contradiction":.95}
    score=Mock(return_value=[good])
    check_nli("점검한다. [출처: a]",e,score)
    assert score.call_args.args[0]==[("점검을 실시한다.","점검한다.")]
    with pytest.raises(ValueError,match="NLI grounding rejected"):
        check_nli("점검한다. [출처: a] [출처: b]",e,lambda p:[good,bad])
    with pytest.raises(ValueError,match="NLI grounding rejected"):
        check_nli("점검한다. [출처: a]",e,lambda p:[{"entailment":.3,"neutral":.6,"contradiction":.1}])

def test_nli_checkpoint_missing_fails_before_import(tmp_path):
    from scripts.local_pair_model import load_nli
    with pytest.raises(ValueError,match="local NLI checkpoint"):
        load_nli(str(tmp_path/"missing"))
