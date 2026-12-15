
from scripts.eval_v9_baseline import evaluate,BASELINE
from scripts.answer_budget import prepare

def test_baseline_never_fabricates_live_delta():
    report=evaluate()
    assert BASELINE["input_tokens"]+BASELINE["output_tokens"]==BASELINE["total_chat_tokens"]
    assert report["shape_matched"]["context_chars"]==1521
    assert report["shape_matched"]["citation_roundtrip"]
    assert report["shape_matched"]["before_bytes"]>report["shape_matched"]["after_bytes"]
    assert report["actual_live_comparison"]["token_delta"] is None
    assert report["external_calls"]==0 and not report["promotion_allowed"]
    assert sum(len(next(iter(s.values()))["items"]) for s in report["sets"].values())==27

def test_composite_budget_cannot_drop_a_whole_part(monkeypatch):
    monkeypatch.setenv("RAG_COMPACT_ANSWER","1")
    monkeypatch.setenv("RAG_ADAPTIVE_ANSWER","1")
    s={"question":"안전모와 안전대 비교","evidence":[{"id":"a","content":"a"*10000,"query_index":1},
                                                    {"id":"b","content":"b"*3000,"query_index":2}]}
    assert prepare(s,2400)[0]["evidence"]==[]
