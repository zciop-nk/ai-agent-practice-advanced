from scripts.verified_answer_cache import store_result
from api.index import specialist,budget_abstention
from scripts.eval_v14_mrc_span import metrics
from scripts.eval_v14_nli_ensemble import evaluate

def test_explicit_cache_flag_without_cache(monkeypatch):
    assert store_result(None,{"usage":{}})["usage"]["answer_cache_hit"] is False
    monkeypatch.setenv("RAG_ANSWER_CHAIN","lcel")
    state={"live":True,"evidence":[],"usage":{"llm_calls":0,"embedding_calls":1}}
    out=specialist(state)
    assert out["usage"]["answer_cache_hit"] is False and out["usage"]["truncated"] is False
    assert out["verification_status"]=="NOT_APPLICABLE"
    assert budget_abstention(state,{})["usage"]["answer_cache_hit"] is False

def test_qa_nli_rejects_unverified_candidates():
    rows=[{"negative":False,"margin":2,"exact":True,"verification":True},{"negative":True,"margin":2,"exact":False,"verification":False}]
    assert metrics(rows,0,verified=True)["normalized_exact_match"]==1
    assert metrics(rows,0,verified=True)["negative_answer_rate"]==0

def test_nli_cascade_never_accepts_without_strong_support():
    e={"entailment":.95,"neutral":.03,"contradiction":.02}
    n={"entailment":.05,"neutral":.94,"contradiction":.01}
    c={"entailment":.01,"neutral":.01,"contradiction":.98}
    out=evaluate([{"label":0},{"label":1},{"label":2}],[e,n,c],[e,e,c])
    assert out["cascade_reject_only"]["strong_model_fraction"]==1/3
    assert out["cascade_reject_only"]["false_support_rate"]==0
