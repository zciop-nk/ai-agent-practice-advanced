
from scripts.answer_evaluation import assess
from agentic.recovery import can_replan,expand_missing_task
from scripts.extractive_recovery import recover
def test_answer_rubric_detects_wrong_facts_and_wrong_citation():
    case={"expected_facts":["수량 8개"],"forbidden_facts":["수량 3개"],"expected_pages":[{"source":"fixture.pdf","page":1}],"expected_status":"ANSWER"}
    body={"answer":"수량 3개","answer_status":"ANSWER","cited_source_ids":["b"],"sources":[{"id":"b","source":"fixture.pdf","page":2}]}
    report=assess(body,case)
    assert not report["rubric_pass"] and report["forbidden_fact_hits"]==1 and report["matched_cited_pages"]==0
    assert assess({"answer":"","answer_status":"ABSTAIN"},case)["false_abstention"]
def test_replan_only_recoverable_failures():
    assert can_replan({"status":"EMPTY"})
    assert can_replan({"status":"FAILED","error":{"retryable":True}})
    assert not can_replan({"status":"FAILED","error":{"retryable":False}})
    assert expand_missing_task("기록 담당은?","VPN-01의 기록 담당은?")=="vpn-01 기록 담당은?"
def test_recovery_returns_only_verbatim_partial():
    got=recover({"question":"점검표 확인 요일은?","evidence":[{"id":"a","content":"점검표 확인 요일은 수요일이다."}]})
    assert got["decision"]=="PARTIAL"
    assert got["answer"]=="점검표 확인 요일은 수요일이다. [출처: a]"
