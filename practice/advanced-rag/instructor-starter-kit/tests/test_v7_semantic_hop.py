
from scripts.semantic_hop import HopProposal,validate_proposal,requested
from scripts.multihop import aggregate

def test_proposal_must_use_actual_quote_and_novel_target():
    row={"id":"a","content":"가상 시설의 담당자는 교육 관리자이다."}
    p=HopProposal(action="FOLLOW",source_id="a",excerpt=row["content"],target="교육 관리자")
    assert requested("담당자의 업무는?")
    link=validate_proposal(p,"담당자의 업무는?",[row])
    assert link=={"query":"교육 관리자","source_id":"a","kind":"semantic"}
    assert validate_proposal(p.model_copy(update={"target":"가짜 관리자"}),"담당자의 업무는?",[row]) is None
    assert validate_proposal(p,"교육 관리자 업무는?",[row]) is None
    first={"evidence":[row],"usage":{"retrieval":{"final_k":2},"llm_calls":1}}
    second={"evidence":[{"id":"b","content":"교육 관리자는 매일 기록을 확인한다."}],"usage":{}}
    got=aggregate(first,second,link)
    assert [r["id"] for r in got["evidence"]]==["a","b"]
    assert got["usage"]["llm_calls"]==1
