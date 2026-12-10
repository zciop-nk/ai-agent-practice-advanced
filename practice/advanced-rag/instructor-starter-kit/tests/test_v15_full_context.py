import pytest
from api import index
from api.rag_lcel import _finish,RagAnswer
from scripts.execution_options import validate_live_options
from scripts.verified_answer_cache import AnswerCache
from scripts.total_chat_budget import allocate

def test_verify_full_source_after_prompt_window(monkeypatch):
    # Force compression via test seam, and require the full source to reach the semantic scorer.
    source={"id":"a","content":"교육 기록 확인이다. 단서가 있다.","source":"f","page":1}
    state={"live":True,"route":"prevention","question":"교육 기록 확인", "evidence":[source]}
    monkeypatch.setenv("RAG_ANSWER_CHAIN","lcel")
    monkeypatch.setenv("RAG_COMPACT_ANSWER","1")
    monkeypatch.setattr("scripts.answer_budget.prepare",lambda s,cap:({**s,"evidence":[{**source,"content":"교육 기록 확인이다."}]},cap,{}))
    out,_,_,_=index.answer_execution(state)
    assert out["evidence"][0]["content"]=="교육 기록 확인이다."
    assert out["verification_evidence"]==[source]
    called=[]
    def nli(pairs):
        called.extend(pairs)
        return [{"entailment":.01,"neutral":.01,"contradiction":.98} for _ in pairs]
    ans=RagAnswer(decision="ANSWER",answer="교육 기록 확인이다. [출처: a]",citations=["a"])
    result=_finish({"parsed":ans,"raw":None},out,"local_nli","abstain",nli,None)
    assert result["verification_status"]=="REJECTED"
    assert called[0][0]==source["content"]
    cache=AnswerCache()
    assert cache.key(out,800,{})!=cache.key({**out,"verification_evidence":[{**source,"content":"다른 단서"}]},800,{})

def test_incompatible_flags_stop_before_live_admission(monkeypatch):
    from fastapi import HTTPException
    monkeypatch.setenv("LIVE_ENABLED","1")
    monkeypatch.setenv("POC_TOKEN","fixture")
    monkeypatch.setenv("RAG_ANSWER_CHAIN","legacy")
    monkeypatch.setenv("RAG_CHAT_BUDGET_800","1")
    with pytest.raises(ValueError):validate_live_options()
    monkeypatch.setattr(index,"take_live_slot",lambda:pytest.fail("admission called"))
    with pytest.raises(HTTPException) as exc:index._authorize_query(index.Query(question="fixture",live=True),"Bearer fixture")
    assert exc.value.status_code==422

def test_budget_small_output_cap_cannot_claim_fit(monkeypatch):
    monkeypatch.setenv("RAG_CHAT_BUDGET_800","1")
    monkeypatch.setattr("scripts.total_chat_budget.validate",lambda:None)
    s={"question":"q","evidence":[{"id":"a","content":"text"}],"usage":{"llm_calls":0}}
    out,_,stats=allocate(s,40,{},count=lambda _:10)
    assert out["evidence"]==[] and stats["chat_budget"]["status"]=="ESTIMATE_EXCEEDS"
