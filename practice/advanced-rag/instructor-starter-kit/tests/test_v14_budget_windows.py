from scripts.budget_windows import compact_state
from scripts.eval_v9_baseline import shape_fixture

def fixture():
    state,_=shape_fixture()
    return {**state,"question":"청색 기록표의 확인 요일은? 청색 기록표의 보관 위치는? 청색 기록표의 확인 담당은?"}

def test_explicit_parts_retain_facts_and_ids():
    s=fixture()
    out=compact_state(s)
    assert len(out["evidence"])==3
    assert sum(len(r["content"]) for r in out["evidence"])<sum(len(r["content"]) for r in s["evidence"])
    for a,b in zip(out["evidence"],s["evidence"]):
        assert a["id"]==b["id"] and a["content"] in b["content"]
        assert b["content"].split(".")[0] in a["content"]

def test_protected_and_contextual_do_not_lose_conditions():
    s=fixture()
    s["evidence"][0]["content"]+=" 다만 예외가 있다."
    assert compact_state(s)["evidence"][0]==s["evidence"][0]
    assert compact_state({**s,"previous_question":"앞 질문"})["evidence"]==s["evidence"]
    assert compact_state({**s,"question":"청색 기록표 전체 원문"})["evidence"]==s["evidence"]
    assert compact_state({**s,"usage":{"retrieval":{"hop_status":"COMPLETE"}}})["evidence"]==s["evidence"]

def test_missing_part_no_trimming():
    s=fixture()
    s["question"]+=" 교육 자료의 없는 항목은?"
    assert compact_state(s)==s
