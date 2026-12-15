from agentic.recovery import missing_original_queries,expand_missing_task
from agentic.harness import Limits
from scripts.eval_v14_pdf_gold import evaluate

def test_partial_recovery_never_hides_other_missing_parts():
    tasks=[{"id":"a","query":"첫 질문"},{"id":"b","query":"둘째 질문"},{"id":"a-r","query":"첫 질문 재검색","replan_of":"a"}]
    results=[{"task_id":"a","status":"EMPTY"},{"task_id":"a-r","status":"OK"},{"task_id":"b","status":"FAILED"}]
    assert missing_original_queries(tasks,results)==["둘째 질문"]
    assert expand_missing_task("교육 기록 담당은?","교육 기록 담당은? VPN-01 위치는?")=="교육 기록 담당은?"

def test_nonfinite_harness_limits_fail_closed(monkeypatch):
    monkeypatch.setenv("AGENT_COST_BUDGET_USD","nan")
    monkeypatch.setenv("AGENT_DEADLINE_S","inf")
    limits=Limits.from_env()
    assert limits.cost_budget_usd==0 and limits.deadline_s==0

def test_image_only_pdf_has_no_fabricated_text_or_caption(tmp_path):
    got=evaluate(tmp_path/"fixture.pdf")
    assert got["image_only_no_native_text"]
    assert got["image_only_no_fabricated_caption"]
