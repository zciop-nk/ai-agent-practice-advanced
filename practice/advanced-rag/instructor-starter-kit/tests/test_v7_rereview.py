
from scripts.multihop import bridge_status,aggregate,target_candidates
from api import index

def row(i,text):
    return {"id":i,"content":text}

def test_existing_target_reused_without_second_call(monkeypatch):
    first={"evidence":[row("a","VPN-01 참조: VPN-02"),row("b","VPN-02 기록 담당은 관리자")],"usage":{"retrieval":{"final_k":2},"embedding_calls":1}}
    monkeypatch.setenv("RAG_PERSONAL_MULTIHOP","1")
    monkeypatch.setattr(index,"_retrieve_personal_once",lambda s:first)
    got=index.retrieve_personal({"question":"VPN-01 참조 문서","live":True})
    assert [r["id"] for r in got["evidence"]]==["a","b"]
    assert got["usage"]["embedding_calls"]==1
    assert got["usage"]["retrieval"]["reused_linked_evidence"]

def test_normal_connection_question_not_reference():
    assert bridge_status("VPN-01 연결 방법",[])[0]=="NOT_REQUESTED"

def test_reference_only_is_not_independent_target_evidence():
    a=row("a","VPN-01 참조: VPN-02")
    b=row("b","VPN-03 참조: VPN-02")
    link={"query":"vpn-02","source_id":"a"}
    assert target_candidates([a],[b],link)==[]
    got=aggregate({"evidence":[a],"usage":{}},{"evidence":[b],"usage":{}},link)
    assert got["evidence"]==[]
