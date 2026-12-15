
from scripts.verified_answer_cache import AnswerCache
from scripts.v6_local_benchmark import efficiency

def test_cache_requires_verified_result_and_exact_scope(monkeypatch):
    now=[0];cache=AnswerCache(limit=2,ttl=10,clock=lambda:now[0])
    s={"question":"q","evidence":[{"id":"a","content":"x"}]}
    k=cache.key(s,800,{})
    cache.put(k,{"answer_status":"ABSTAIN","verification_status":"PASSED"})
    assert cache.get(k) is None
    value={"answer_status":"ANSWER","verification_status":"PASSED","answer":"fact","cited_source_ids":["a"]}
    cache.put(k,value)
    got=cache.get(k);got["cited_source_ids"].append("b")
    assert cache.get(k)["cited_source_ids"]==["a"]
    assert cache.key({**s,"evidence":[{"id":"a","content":"changed"}]},800,{})!=k
    monkeypatch.setenv("DB_SCHEMA","ax2_other")
    assert cache.key(s,800,{})!=k
    now[0]=10
    assert cache.get(k) is None

def test_efficiency_does_not_treat_missing_tokens_as_zero():
    row={"expected_status":"ANSWER","answer_rubric":{"rubric_pass":True},"expected_match":True,
         "http":200,"client_elapsed_ms":200,"input_tokens":100,"output_tokens":20}
    out=efficiency({"live":True,"results":[row,{**row,"expected_match":False}]})
    assert out["accuracy"]==.5 and out["tokens_per_correct"]==240 and out["ms_per_correct"]==400
    assert efficiency({"live":True,"results":[{**row,"input_tokens":None}]})["tokens"] is None
    assert efficiency({"live":False,"results":[row]})["scope"].startswith("MOCK")
