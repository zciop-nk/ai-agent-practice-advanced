from scripts.answer_budget import prepare
from scripts.extractive_recovery import recover
from api import index
from scripts.eval_calibrated_reader import choose_threshold,select,lexical_overlap,relevant_training_window

def test_composite_budget_preserves_query_zero(monkeypatch):
    monkeypatch.setenv("RAG_ADAPTIVE_ANSWER","1")
    monkeypatch.setenv("RAG_COMPACT_ANSWER","1")
    state={"question":"안전모와 안전대의 차이 비교","evidence":[
        {"id":"b","query_index":1,"content":"나"*11000},
        {"id":"a","query_index":0,"content":"가"*2000}]}
    assert prepare(state,800)[0]["evidence"]==[]

def test_dropped_original_conflict_blocks_recovery():
    a={"id":"a","content":"교육 관리자 업무는 기록 확인이다."}
    b={"id":"b","content":"교육 관리자 업무는 장비 확인이다."}
    assert recover({"question":"교육 관리자 업무","evidence":[a]})
    assert recover({"question":"교육 관리자 업무","evidence":[a],"verification_evidence":[a,b]}) is None

def test_dropped_originals_retained_for_verification(monkeypatch):
    from scripts import answer_budget
    monkeypatch.setenv("RAG_ANSWER_CHAIN","lcel")
    monkeypatch.setenv("RAG_LEAN_ANSWER","0")
    monkeypatch.setenv("RAG_CHAT_BUDGET_800","0")
    monkeypatch.setenv("RAG_REASONING_EFFORT_MODEL","")
    a={"id":"a","content":"교육 관리자 업무는 기록 확인이다."}
    b={"id":"b","content":"교육 관리자 업무는 장비 확인이다."}
    monkeypatch.setattr(answer_budget,"prepare",lambda s,c:({**s,"evidence":[a]},c,{}))
    s,_,_,_=index.answer_execution({"question":"교육 관리자 업무","evidence":[a,b]})
    assert s["verification_evidence"]==[a,b]

def test_calibration_uses_risk_cap_and_fixed_gate():
    p={"rank":1,"source":"a","text":"서울","start":0,"end":2,"margin":8}
    n={**p,"margin":-4}
    cases=[{"id":"p","negative":False,"source":"a","gold":["서울"],"rows":[{"source":"a","content":"서울"}],"retrieval_ms":1},
           {"id":"n","negative":True,"source":"a","gold":[],"rows":[{"source":"a","content":"서울"}],"retrieval_ms":1}]
    record=[([p],1),([n],1)]
    c=choose_threshold(cases,[record,record,record])
    assert c["risk_cap_met"] and c["selected"]["grounded_exact_match"]==1
    assert c["selected"]["negative_oracle_answer_rate"]==0
    assert select([p],[{**p,"source":"b"}],0,primary_gate=0) is None

def test_window_overlap_prefers_question_subject():
    assert lexical_overlap("교육 관리자 업무","교육 관리자 업무 기록 확인")>lexical_overlap("교육 관리자 업무","부산 항구")
