import json
from scripts.lean_answer import messages
from scripts.eval_v9_baseline import shape_fixture

def test_packed_metadata_is_lossless_and_not_larger(monkeypatch):
    state,_=shape_fixture()
    for row in state["evidence"]:
        row["material"]="synthetic"
        row["notice"]="가상 교육 자료입니다. 실제 기준이 아닙니다."
        row["version"]=2
    monkeypatch.setenv("RAG_LEAN_PACKED","0")
    old=messages(state)
    monkeypatch.setenv("RAG_LEAN_PACKED","1")
    new=messages(state)
    orig,obj=json.loads(old[1][1]),json.loads(new[1][1])
    assert obj["q"]==orig["q"]
    assert [{**obj.get("common",{}),**r} for r in obj["evidence"]]==orig["evidence"]
    assert sum(len(x[1].encode()) for x in new)<=sum(len(x[1].encode()) for x in old)
    assert [r["text"] for r in orig["evidence"]]
