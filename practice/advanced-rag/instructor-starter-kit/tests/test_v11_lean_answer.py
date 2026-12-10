import json
import pytest
from scripts.lean_answer import LeanAnswer,messages,decode_lean
from scripts.compact_answer import decode
from scripts.eval_v9_baseline import shape
from api import index

def state():
    return {"question":"안전대 기준","previous_question":"앞 질문",
            "evidence":[{"id":"a"*64+":1:0","source":"fixture.pdf","page":1,"version":2,
                         "material":"synthetic","notice":"가상 자료","content":"가상 자료 안전대 2개를 준비한다."}]}

def test_lean_preserves_context_metadata_and_citations():
    s=state()
    obj=json.loads(messages(s)[1][1])
    assert obj["prev"]=="앞 질문"
    assert obj["evidence"]==[{"r":"S1","text":"안전대 2개를 준비한다.","m":"synthetic",
                             "n":"가상 자료","f":"fixture.pdf","p":1,"v":2}]
    assert s["evidence"][0]["id"] not in messages(s)[1][1]
    assert decode_lean({"d":"A","s":[{"t":"안전대 2개를 준비한다.","r":["S1"]}]},s)==decode(
        {"decision":"ANSWER","sentences":[{"text":"안전대 2개를 준비한다.","sources":["S1"]}]},s)

@pytest.mark.parametrize("raw",[
    {"d":"N","s":[{"t":"사실.","r":["S1"]}]},
    {"d":"A","s":[]},
    {"d":"A","s":[{"t":"사실.","r":["S2"]}]},
    {"d":"A","s":[{"t":"사실. 추가 사실.","r":["S1"]}]},
    {"d":"A","s":[{"t":"사실.","r":["S1","S1"]}]},
    {"d":"A","s":[{"t":"사실.","r":[]}]},
])
def test_lean_reuses_strict_decoder(raw):
    with pytest.raises(ValueError):decode_lean(raw,state())

def test_lean_cap_and_opt_in(monkeypatch):
    monkeypatch.setenv("RAG_LEAN_ANSWER","1")
    monkeypatch.setenv("RAG_ANSWER_CHAIN","lcel")
    monkeypatch.setenv("RAG_COMPACT_ANSWER","1")
    monkeypatch.setenv("RAG_ADAPTIVE_ANSWER","0")
    monkeypatch.setenv("RAG_SENTENCE_EVIDENCE","0")
    monkeypatch.setenv("CHAT_MAX_TOKENS","2400")
    assert index.answer_execution(state())[1]==800
    monkeypatch.setenv("CHAT_MAX_TOKENS","500")
    assert index.answer_execution(state())[1]==500
    monkeypatch.setenv("RAG_COMPACT_ANSWER","0")
    with pytest.raises(ValueError):index.answer_execution(state())

def test_shape_matched_wire_savings():
    r=shape()
    assert r["lean_citation_roundtrip"]
    assert r["lean_output_bytes"]<r["output_after_bytes"]
    assert r["lean_input_bytes"]<r["before_bytes"]
