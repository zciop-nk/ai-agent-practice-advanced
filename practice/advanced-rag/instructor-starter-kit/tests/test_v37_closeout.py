"""Regression gates for final remote hardening; no private data or paid calls."""
import json,sys
from scripts.lean_answer import messages
from scripts.answer_evaluation import assess
from scripts.pdf_figure_review import candidates
from scripts import v21_local_acceptance as preflight

def test_token_counter_can_choose_shorter_wire_even_if_bytes_differ(monkeypatch):
    monkeypatch.setenv("RAG_LEAN_PACKED","1")
    state={"question":"질문","evidence":[{"id":"a","content":"본문","material":"synthetic"},{"id":"b","content":"설명","material":"synthetic"}]}
    def prefer_plain(s):return 1000 if "common fields" in s else 1
    def prefer_packed(s):return 1 if "common fields" in s else 1000 if s.startswith("Safety RAG") else 1
    plain=messages(state,token_counter=prefer_plain)
    packed=messages(state,token_counter=prefer_packed)
    assert "common fields" not in plain[0][1] and "common fields" in packed[0][1]
    a,b=json.loads(plain[1][1]),json.loads(packed[1][1])
    assert [{**b.get("common",{}),**r} for r in b["evidence"]]==a["evidence"]

def test_labeled_wrong_status_cannot_pass_rubric():
    result=assess({"answer":"기록 확인","answer_status":"PARTIAL"},{"expected_status":"ANSWER","expected_facts":["기록 확인"]})
    assert result["required_fact_hits"]==1 and not result["status_match"] and not result["rubric_pass"]

def test_preflight_mismatched_db_is_hold(tmp_path,monkeypatch):
    pdf=tmp_path/"fixture.pdf";pdf.write_bytes(b"fixture")
    env=tmp_path/"fixture.env";env.write_text("")
    report=tmp_path/"report.json"
    monkeypatch.setattr(preflight,"inspect_pdf",lambda p:({"code":0},[{"id":"a"}]))
    monkeypatch.setattr(preflight,"read_personal",lambda *a:{"status":"PASS","pdf_match_status":"DIFFERENT"})
    monkeypatch.setattr(sys,"argv",["preflight","--pdf",str(pdf),"--env-file",str(env),"--read-personal-db","--report",str(report)])
    assert preflight.main()==1
    assert json.loads(report.read_text())["preflight_status"]=="HOLD"

def test_invalid_caption_geometry_does_not_become_candidate():
    assert candidates([{"text":"Figure 1 Test","bbox_pdf":[0,20,float("nan"),30]}],[],100)==[]
