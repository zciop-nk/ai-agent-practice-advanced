from scripts.context_window_review import add_alternative_window
from scripts.total_chat_budget import estimate
from scripts.lean_answer import messages,LeanAnswer
from scripts.compact_answer import dump

def test_dual_source_keeps_all_original_context_and_budget():
    rows=[{"id":"a","content":"가"*180+"원문"+"나"*180},{"id":"b","content":"다"*180+"추가"+"라"*180}]
    baseline=[{**rows[0],"content":rows[0]["content"][130:230]}]
    alternate={"rank":2,"start":180,"end":182,"text":"추가"}
    count=lambda q,rs:100+sum(len(r["content"]) for r in rs)
    got=add_alternative_window("질문",rows,baseline,[alternate],count,limit=300)
    assert got[0]==baseline[0] and len(got)==2 and "추가" in got[1]["content"]
    assert count("질문",got)<=300
    assert add_alternative_window("질문",rows,baseline,[alternate],count,limit=205)==baseline

def test_dual_same_source_extension_never_replaces_original():
    text="가"*120+"원문"+"나"*100+"정답"+"다"*120
    rows=[{"id":"a","content":text}]
    baseline=[{"id":"a","content":text[100:170]}]
    pred={"rank":1,"start":222,"end":224,"text":"정답"}
    got=add_alternative_window("q",rows,baseline,[pred],lambda q,rs:sum(len(r["content"]) for r in rs),limit=250)
    assert len(got)==1 and baseline[0]["content"] in got[0]["content"]
    assert "정답" in got[0]["content"] and got[0]["content"] in text

def test_estimate_matches_normalized_grounding_mode(monkeypatch):
    monkeypatch.setenv("RAG_GROUNDING_MODE"," Extractive ")
    monkeypatch.setenv("RAG_LEAN_PACKED","0")
    state={"question":"질문","evidence":[{"id":"a","content":"원문"}]}
    count=len
    expected=sum(count(s) for _,s in messages(state,extractive=True))+count(dump(LeanAnswer.model_json_schema()))
    assert estimate(state,count)==expected
