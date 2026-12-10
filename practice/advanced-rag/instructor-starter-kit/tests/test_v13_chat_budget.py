import pytest
from scripts.total_chat_budget import allocate,validate,LIMIT
from api.index import budget_abstention

def state():
    return {"question":"교육 자료 확인","route":"prevention","evidence":[{"id":"a","source":"f","page":1,"content":"교육 자료 확인은 수요일이다."}],"usage":{"llm_calls":0}}

@pytest.fixture
def configured(monkeypatch):
    for k,v in {"RAG_CHAT_BUDGET_800":"1","RAG_ANSWER_CHAIN":"lcel","RAG_COMPACT_ANSWER":"1","RAG_LEAN_ANSWER":"1","RAG_PERSONAL_SEMANTIC_HOP":"0","CHAT_MODEL":"fixture","RAG_BUDGET_TOKENIZER_MODEL":"fixture","RAG_LOCAL_TOKENIZER_JSON":"fixture"}.items():monkeypatch.setenv(k,v)

def test_estimate_budget_without_evidence_loss(configured):
    s=state()
    out,cap,stats=allocate(s,800,{},count=lambda text:100)
    assert out==s and cap==404
    assert stats["chat_budget"]["input_estimate"]+cap+stats["chat_budget"]["framing_reserve"]==LIMIT

def test_over_budget_no_generation(configured):
    s,_,stats=allocate(state(),800,{},count=lambda text:300)
    assert not s["evidence"]
    assert stats["chat_budget"]["status"]=="ESTIMATE_EXCEEDS"
    assert "토큰 예산" in budget_abstention(s,stats)["answer"]

def test_planner_and_tokenizer_mismatch_fail_closed(configured,monkeypatch):
    monkeypatch.setenv("RAG_PERSONAL_SEMANTIC_HOP","1")
    with pytest.raises(ValueError):validate()
    monkeypatch.setenv("RAG_PERSONAL_SEMANTIC_HOP","0")
    monkeypatch.setenv("RAG_BUDGET_TOKENIZER_MODEL","other")
    with pytest.raises(ValueError):validate()

def test_disabled_preserves_existing_path(monkeypatch):
    monkeypatch.setenv("RAG_CHAT_BUDGET_800","0")
    s=state()
    assert allocate(s,2400,{},count=lambda _:1)==(s,2400,{})
