import pytest
from api.rag_lcel import RagAnswer,_finish
from scripts.extractive_recovery import recover
from scripts.multihop import target_candidates
from scripts.adaptive_context_review import reduce_context
from scripts.pdf_visual_labels import quarantine

def state():
    return {"question":"점검표 확인 요일은?","evidence":[{"id":"a","content":"점검표 확인 요일은 수요일이다."}]}

def test_rejected_generated_answer_recovers_only_original(monkeypatch):
    monkeypatch.setenv("RAG_EXTRACTIVE_RECOVERY","1")
    bad=RagAnswer(decision="ANSWER",answer="금요일이다. [출처: missing]",citations=["missing"])
    out=_finish({"parsed":bad,"raw":None},state(),"extractive","abstain",None,None)
    assert out["answer_status"]=="PARTIAL"
    assert out["recovery_status"]=="EXTRACTIVE_CANDIDATE"
    assert "수요일" in out["answer"] and "금요일" not in out["answer"]
    monkeypatch.delenv("RAG_EXTRACTIVE_RECOVERY")
    assert _finish({"parsed":bad,"raw":None},state(),"extractive","abstain",None,None)["verification_status"]=="REJECTED"

def test_rejected_answer_never_recovers_with_ambiguous_evidence(monkeypatch):
    monkeypatch.setenv("RAG_EXTRACTIVE_RECOVERY","1")
    s=state()
    s["evidence"].append({"id":"b","content":"점검표 확인 요일은 금요일이다."})
    bad=RagAnswer(decision="ANSWER",answer="금요일이다. [출처: missing]",citations=["missing"])
    assert _finish({"parsed":bad,"raw":None},s,"extractive","abstain",None,None)["answer_status"]=="ABSTAIN"
    with pytest.raises(ValueError):
        _finish({"parsed":bad,"raw":None},s,"extractive","error",None,None)

def test_recovery_duplicate_or_missing_verification_id_rejected():
    s=state()
    assert recover({**s,"evidence":s["evidence"]*2}) is None
    assert recover({**s,"verification_evidence":[]}) is None

def test_multihop_same_document_revision_must_match():
    anchor={"id":"a","document_id":"d","version":"1","content":"VPN-01 참조: VPN-02"}
    target={"id":"b","document_id":"d","version":"2","content":"VPN-02 교육 기록"}
    link={"query":"vpn-02","source_id":"a"}
    assert not target_candidates([anchor],[target],link)
    assert target_candidates([anchor],[{**target,"version":"1"}],link)
    assert target_candidates([anchor],[{**target,"document_id":"other"}],link)

def test_adaptive_candidate_preserves_protected_context():
    rows=[{"id":str(i),"content":"교육 관리자 담당 업무를 확인한다."} for i in range(4)]
    got,reason=reduce_context("교육 관리자 담당 업무는?",rows)
    assert len(got)==2 and reason=="TWO_ANCHOR_MATCHES"
    assert len(reduce_context("교육 관리자 담당 업무는?",rows[:3]+[{"id":"x","content":"다만 예외가 있다."}])[0])==4
    assert len(reduce_context("교육 관리자 업무 비교",rows)[0])==4

def test_quarantine_explicit_page():
    pages=[{"page":i,"tables":[{"bbox_top_origin":[0,0,100,100],"cells":[]}]} for i in (1,2)]
    quarantine(pages,[{"bar_bounds_pdf":[10,10,90,90]}],100,page_number=2)
    assert "classification" not in pages[0]["tables"][0]
    assert pages[1]["tables"][0]["classification"]=="CHART_CONFLICT_REVIEW"
