"""Budget overflow recovery and exact span scan regression."""
from api import index
from scripts.eval_v14_mrc_span import best_span
from scripts.extractive_recovery import recover_budget
import pytest

@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("RAG_EXTRACTIVE_RECOVERY","1")
    monkeypatch.setenv("RAG_GROUNDING_MODE","extractive")
    return {"live":True,"question":"교육 관리자 업무","evidence":[{"id":"a","content":"교육 관리자 업무는 기록 확인이다.","source":"fixture","page":1}],"usage":{"llm_calls":0,"embedding_calls":1}}

def test_budget_recovery_verified_and_zero_generation(configured):
    stats={"chat_budget":{"status":"ESTIMATE_EXCEEDS","limit":800}}
    out=index.budget_recovery(configured,stats)
    assert out and out["answer_status"]=="PARTIAL" and out["verification_status"]=="PASSED"
    assert out["cited_source_ids"]==["a"] and out["usage"]["llm_calls"]==0
    assert out["usage"]["answer_policy"]["chat_budget"]["status"]=="NO_GENERATION_RECOVERY"

def test_budget_recovery_refuses_synthetic_qualifier_and_nli(configured,monkeypatch):
    stats={"chat_budget":{"status":"ESTIMATE_EXCEEDS"}}
    row=configured["evidence"][0]
    assert recover_budget({**configured,"evidence":[{**row,"material":"synthetic"}]}) is None
    assert recover_budget({**configured,"evidence":[{**row,"content":row["content"]+" 다만 예외가 있다."}]}) is None
    monkeypatch.setenv("RAG_GROUNDING_MODE","local_nli")
    assert index.budget_recovery(configured,stats) is None

def test_span_scan_preserves_tie_and_ignores_invalid_start():
    result=best_span("서울 부산",[(0,0),(-1,2),(0,2),(3,5),(0,0)],[None,1,1,1,None],
                     [0,100,5,5,0],[0,100,5,5,0],0)
    assert result=={"start":0,"end":2,"text":"서울","margin":10.0}
