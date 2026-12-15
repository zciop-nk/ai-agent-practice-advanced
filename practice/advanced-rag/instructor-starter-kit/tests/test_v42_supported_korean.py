from scripts.eval_v14_mrc_span import top_spans,best_span
from scripts.eval_v28_retrieved_qa import supported_candidate,ranked_candidates
import pytest

def test_shortlist_first_preserves_baseline():
    args=("서울 부산",[(0,0),(0,2),(3,5),(0,0)],[None,1,1,None],[0,8,7,0],[0,7,8,0],0)
    assert top_spans(*args)[0]==best_span(*args)
    assert len(top_spans(*args))==3

def test_supported_alternate_recovers_boundary_without_mixing_logits():
    primary=[{"text":"서울시","start":0,"end":3,"margin":12,"rank":1,"source":"a",
              "alternatives":[{"text":"서울시","start":0,"end":3,"margin":12},{"text":"서울","start":0,"end":2,"margin":11}]}]
    korean=[{"text":"서울","start":0,"end":2,"margin":100,"rank":1,"source":"a"}]
    result=supported_candidate(primary,korean,threshold=10)
    assert result["text"]=="서울" and result["margin"]==11
    assert supported_candidate(primary,korean,threshold=13) is None
    assert supported_candidate(primary,[{**korean[0],"source":"b"}],threshold=0) is None

def test_same_text_at_different_offset_not_consensus():
    p=[{"text":"서울","start":0,"end":2,"margin":12,"rank":1,"source":"a"}]
    k=[{"text":"서울","start":8,"end":10,"margin":100,"rank":1,"source":"a"}]
    assert supported_candidate(p,k) is None
    assert supported_candidate(p,k,policy="shortlist_fallback")==p[0]

def test_invalid_alternate_span_rejected():
    def score(q,text):return {"text":"서울","start":0,"end":2,"margin":12,"alternatives":[{"text":"부산","start":0,"end":2,"margin":11}]}
    with pytest.raises(ValueError,match="alternative"):
        ranked_candidates("q",[{"id":"a","content":"서울","source":"a"}],score,{})
