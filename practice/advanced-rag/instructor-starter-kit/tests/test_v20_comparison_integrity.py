from scripts.v6_local_benchmark import summarize,strict_result
from scripts.eval_v10_live_compare import valid
from tests.test_v10_live_compare import row

def test_citation_metadata_must_match_visible_answer():
    case={"expected_status":"ANSWER","expected_facts":["수량 8개"]}
    body={"mode":"LIVE","answer_status":"ANSWER","answer":"수량 8개 [출처: b]","cited_source_ids":["a"],"sources":[{"id":"a"}]}
    assert summarize(body,case,True)["citations_valid"] is False
    body["answer"]="수량 8개 [출처: a]"
    assert summarize(body,case,True)["citations_valid"] is True
    body["sources"].append({"id":"a"})
    assert summarize(body,case,True)["citations_valid"] is False

def test_rubric_contradictory_counts_are_rejected():
    r=row()
    r["answer_rubric"]["required_fact_hits"]=0
    assert not valid(r)
    r["answer_rubric"]["required_fact_hits"]=1
    assert strict_result(r)
    r["input_tokens"]=None
    assert not strict_result(r)

def test_hidden_citation_not_valid():
    body={"mode":"LIVE","answer_status":"ANSWER","answer":"수량 8개 `[출처: a]`","cited_source_ids":["a"],"sources":[{"id":"a"}]}
    assert not summarize(body,{},True)["citations_valid"]
