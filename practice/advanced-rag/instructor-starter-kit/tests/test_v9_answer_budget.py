
import pytest
from scripts.answer_budget import policy,prepare,extract_window,reasoning_kwargs
from scripts.retrieval_policy import evidence_budget

def test_policy_boundaries():
    assert policy("VPN-01 오류코드",2000)["kind"]=="exact"
    assert policy("안전모와 안전대 차이",2000)["kind"]=="complex"
    assert policy("안전모",800)["max_output_tokens"]==800
    assert evidence_budget(["VPN-01 오류코드"],question_policy=True)==3
    assert evidence_budget(["안전모와 안전대 차이"],question_policy=True)==6

def test_context_scope_and_no_truncated_sentences(monkeypatch):
    monkeypatch.setenv("RAG_COMPACT_ANSWER","1")
    monkeypatch.setenv("RAG_ADAPTIVE_ANSWER","1")
    s={"question":"VPN-01 오류코드","evidence":[{"id":"a","content":"a"*3000},{"id":"b","content":"b"*3000}]}
    chosen,cap,stats=prepare(s,2000)
    assert [r["id"] for r in chosen["evidence"]]==["a"]
    assert cap==1200 and stats["context_chars_after"]==3000
    s["usage"]={"retrieval":{"hop_status":"COMPLETE"}}
    assert prepare(s,2000)[0]["evidence"]==[]

def test_extract_preserves_qualifiers():
    r={"content":"안전모 기준은 1개 이상이다. "+ "다만 예외 조항이 있다. "*50}
    assert extract_window("안전모 기준",r)==r["content"]

def test_reasoning_model_requires_explicit_match(monkeypatch):
    assert reasoning_kwargs({})=={}
    monkeypatch.setenv("RAG_REASONING_EFFORT_MODEL","verified")
    monkeypatch.setenv("CHAT_MODEL","other")
    with pytest.raises(ValueError):reasoning_kwargs({"reasoning_effort":"low"})
    monkeypatch.setenv("CHAT_MODEL","verified")
    assert reasoning_kwargs({"reasoning_effort":"low"})=={"reasoning_effort":"low"}
