from concurrent.futures import ThreadPoolExecutor
import pytest
from agentic.harness import Harness,HarnessStop,Limits
from scripts.eval_v28_retrieved_qa import best_candidate,item,summarize

def test_concurrent_cost_reservations_and_embedding_admission():
    h=Harness(Limits(cost_budget_usd=.0006,max_llm_calls=4,max_embedding_calls=2))
    def attempt(_):
        try:h.admit("llm",tokens=100,output_tokens=1000);return True
        except HarnessStop as exc:
            assert exc.code=="COST_BUDGET"
            return False
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(attempt,range(4)))==1
    with pytest.raises(HarnessStop,match="COST_BUDGET"):
        h.admit("embedding",tokens=10000)
    assert h.snapshot()["embedding_calls"]==0
    with pytest.raises(HarnessStop,match="INVALID_TOKEN_RESERVATION"):
        h.admit("embedding",tokens=-1)

def test_legacy_checkpoint_cost_reservation_is_conservative():
    h=Harness(Limits(cost_budget_usd=.0005),usage={"reserved_tokens":1000})
    with pytest.raises(HarnessStop,match="COST_BUDGET"):h.admit("embedding",tokens=1)

def test_qa_candidate_validates_span_and_source():
    rows=[{"id":"a","source":"other","content":"서울"},{"id":"b","source":"gold","content":"서울"}]
    calls=[]
    def scorer(q,t):
        calls.append(t);return {"text":t,"start":0,"end":len(t),"margin":12}
    cache={}
    pred=best_candidate("어디?",rows,scorer,cache)
    assert pred["source"]=="other"
    assert best_candidate("어디?",rows,scorer,cache)==pred and len(calls)==2
    pos=item(pred,{"서울"},"gold",False)
    neg=item(None,set(),"gold",True)
    result=summarize([pos,neg],10)
    assert result["text_exact_match"]==1 and result["grounded_exact_match"]==0
    assert result["wrong_answer_rate"]==1 and result["negative_oracle_answer_rate"]==0
    with pytest.raises(ValueError,match="invalid local QA span"):
        best_candidate("어디?",rows,lambda q,t:{"text":"다른","start":0,"end":2,"margin":12},{})
