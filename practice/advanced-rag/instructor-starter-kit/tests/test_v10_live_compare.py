import pytest
from scripts.eval_v10_live_compare import compare, tokens

def row(case="positive", repeat=1, **kw):
    return {"case":case,"repeat":repeat,"case_fingerprint":"a"*64,"http":200,"mode":"LIVE","rubric_labeled":True,
            "expected_status":"ANSWER","answer_status":"ANSWER","expected_match":True,
            "answer_present":True,"truncated":False,"citations_valid":True,"citation_count":1,
            "verification_status":"PASSED","answer_cache_hit":False,"llm_calls":1,
            "input_tokens":100,"output_tokens":50,"reasoning_tokens":20,
            "server_elapsed_ms":1000,"client_elapsed_ms":1100,
            "answer_rubric":{"rubric_pass":True,"required_fact_count":1,
                             "forbidden_fact_count":0,"expected_cited_pages":1},**kw}

# Keyword overrides are merged after the defaults.
def make(**kw):
    r=row()
    r.update(kw)
    return r

def report(*rows):
    return {"live":True,"requests":len(rows),"results":list(rows)}

def negative():
    return make(case="negative",expected_status="ABSTAIN",answer_status="ABSTAIN",
                citation_count=0,verification_status="NOT_APPLICABLE",llm_calls=0,
                input_tokens=None,output_tokens=None,reasoning_tokens=None,
                answer_rubric={"rubric_pass":True,"required_fact_count":0,
                               "forbidden_fact_count":1,"expected_cited_pages":0})

def pair(x, y, attested=True):
    return compare(report(x,negative()),report(y,negative()),same_conditions=attested)

def test_cold_paired_comparison_and_reasoning_not_double_counted():
    out=pair(row(),make(input_tokens=70,output_tokens=35,server_elapsed_ms=700))
    assert out["comparison_status"]=="COMPARABLE"
    assert out["positive"]["chat_tokens_median_reduction_pct"]==30
    assert out["positive"]["server_ms_median_reduction_pct"]==30
    assert out["historical_comparison_status"]=="NOT_COMPARABLE"
    assert out["promotion_allowed"] is False
    assert tokens(negative())==0

@pytest.mark.parametrize("changes,reason",[
    ({"answer_cache_hit":True},"CACHE_HIT_OR_UNKNOWN"),
    ({"verification_status":None},"CANDIDATE_QUALITY_FAILURE"),
    ({"citation_count":0},"CANDIDATE_QUALITY_FAILURE"),
    ({"input_tokens":None},"TOKEN_USAGE_MISSING"),
    ({"server_elapsed_ms":None},"TIMING_MISSING"),
    ({"http":503,"error":"HTTP_ERROR"},"CANDIDATE_QUALITY_FAILURE"),
    ({"answer_status":"ABSTAIN","expected_match":False},"CANDIDATE_QUALITY_FAILURE"),
    ({"mode":"MOCK"},"CANDIDATE_QUALITY_FAILURE"),
    ({"answer_rubric":{"rubric_pass":True,"required_fact_count":2,
       "forbidden_fact_count":0,"expected_cited_pages":1}},"RUBRIC_SHAPE_MISMATCH"),
])
def test_holds_never_publish_reduction(changes,reason):
    out=pair(row(),make(**changes))
    assert out["comparison_status"]=="HOLD"
    assert reason in out["hold_reasons"]
    assert "chat_tokens_median_reduction_pct" not in out["positive"]

def test_missing_attestation_and_negative_case_hold():
    assert "CONDITIONS_NOT_ATTESTED" in pair(row(),row(),False)["hold_reasons"]
    assert "NO_ABSTENTION_CASES" in compare(report(row()),report(row()),same_conditions=True)["hold_reasons"]

def test_repeats_and_missing_requests_rejected():
    with pytest.raises(ValueError):
        compare(report(row(),row()),report(row(),negative()))
    with pytest.raises(ValueError):
        compare(report(row()),report(row(repeat=2)))
    with pytest.raises(ValueError):
        compare({"live":True,"requests":2,"results":[row()]},report(row()))

def test_planner_usage_is_included_and_missing_is_unknown():
    assert tokens(make(llm_calls=2,planner_input_tokens=15,planner_output_tokens=5))==170
    assert tokens(make(llm_calls=2)) is None
    assert tokens(make(planner_input_tokens=15)) is None

def test_empty_rubric_does_not_count_as_independent_label():
    empty={"rubric_pass":True,"required_fact_count":0,
           "forbidden_fact_count":0,"expected_cited_pages":0}
    out=pair(row(),make(answer_rubric=empty))
    assert "CANDIDATE_QUALITY_FAILURE" in out["hold_reasons"]
    neg=negative()
    neg["answer_rubric"]=empty
    out=compare(report(row(),neg),report(row(),neg),same_conditions=True)
    assert out["comparison_status"]=="HOLD"

def test_total_800_target_is_per_request_and_quality_conditioned():
    out=pair(row(),make(input_tokens=500,output_tokens=300))
    assert out["total_token_target"]["status"]=="PASS"
    out=pair(row(),make(input_tokens=500,output_tokens=301))
    assert out["total_token_target"]["status"]=="FAIL"
    out=pair(row(),make(input_tokens=10,output_tokens=10,verification_status=None))
    assert out["total_token_target"]["status"]=="HOLD"
    assert out["total_token_target"]["quality_and_budget_pass"]==1

def test_measured_budget_failure_is_distinct_from_quality_failure():
    out=pair(row(),make(input_tokens=500,output_tokens=301,budget_status="ACTUAL_EXCEEDS"))
    assert out["comparison_status"]=="COMPARABLE"
    assert out["total_token_target"]["status"]=="FAIL"
    neg=negative()
    neg["budget_status"]="ESTIMATE_EXCEEDS"
    out=compare(report(row(),negative()),report(row(),neg),same_conditions=True)
    assert out["comparison_status"]=="HOLD"


def test_changed_question_or_rubric_holds_even_with_same_shape():
    from scripts.v6_local_benchmark import case_fingerprint
    x={"id":"q","question":"첫 질문","expected_facts":["A"]}
    y={**x,"question":"다른 질문"}
    a,b=case_fingerprint(x,"fixture-only"),case_fingerprint(y,"fixture-only")
    assert a!=b and a==case_fingerprint(dict(reversed(list(x.items()))),"fixture-only")
    assert "CASE_FINGERPRINT_MISMATCH" in pair(make(case_fingerprint=a),make(case_fingerprint=b))["hold_reasons"]
    assert "CASE_FINGERPRINT_MISSING" in pair(row(),make(case_fingerprint=None))["hold_reasons"]
    assert tokens(make(input_tokens=1.5)) is None
    assert tokens(make(llm_calls=1,planner_input_tokens=3,planner_output_tokens=2)) is None
    assert tokens(make(llm_calls=0,input_tokens=1)) is None
