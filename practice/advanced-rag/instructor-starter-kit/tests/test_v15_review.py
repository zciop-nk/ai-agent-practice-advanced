from scripts.v6_local_benchmark import summarize
from scripts.budget_windows import PROTECTED
from scripts.query_context import contextual_question
from scripts.verified_answer_cache import AnswerCache

def test_missing_usage_cannot_become_cold_verified_run():
    body={"mode":"LIVE","answer":"test","usage":{"llm_calls":1},"sources":[],"cited_source_ids":[]}
    result=summarize(body,{},True)
    assert result["answer_cache_hit"] is None
    assert result["truncated"] is None

def test_context_partial_overlap_does_not_inherit_wrong_id():
    previous="VPN-01과 VPN-02 기준"
    assert contextual_question("VPN-02 기준?",previous)=="VPN-02 기준?"
    assert contextual_question("VPN-02와 앞의 기준 비교",previous).startswith(previous)
    assert PROTECTED.search("This does not apply unless authorized.")
    assert PROTECTED.search("Minimum requirement")

def test_cache_rejects_incomplete_result():
    c=AnswerCache()
    result={"answer_status":"ANSWER","verification_status":"PASSED","answer":"test","usage":{"truncated":True}}
    c.put(b"k",result)
    assert c.get(b"k") is None
