from scripts.eval_adapted_reader import literal_spans,span_labels,training_rows,evaluate
import pytest

def row(guid,context,negative=False):
    return {"guid":guid,"context":context,"question":"수도는?","is_impossible":negative,
            "answers":{"text":[] if negative else ["서울"],"answer_start":[] if negative else [0]}}

def test_literal_training_offsets_and_null():
    assert literal_spans(row("a","서울이다."))==[(0,2)]
    assert literal_spans(row("a","서울이다.",True))==[]
    assert span_labels([(0,0),(0,2),(2,4)],[None,1,1],0,[(0,2)])==(1,1)
    assert span_labels([(0,0),(0,3)],[None,1],0,[(0,2)]) is None

def test_training_excludes_all_validation_contexts_and_guids():
    validation=[row("v","서울 수도")]
    train=[row("a","서울 수도"),row("v","서울 다름"),row("b","서울은 수도이다"),row("n","부산이다",True)]
    got=training_rows(train,validation,positive=1,negative=1)
    assert {r["guid"] for r in got}=={"b","n"}
    with pytest.raises(ValueError):training_rows(train,validation,positive=2,negative=1)

def test_adapted_evaluation_has_no_false_token_claim():
    r={"id":"a","source":"a","content":"서울이다."}
    p={"rank":1,"source":"a","start":0,"end":2,"text":"서울","margin":5}
    cases=[{"id":"p","negative":False,"source":"a","gold":["서울"],"rows":[r],"retrieval_ms":1},
           {"id":"n","negative":True,"source":"a","gold":[],"rows":[r],"retrieval_ms":1}]
    report=evaluate(cases,[[([p],1),([],1)]]*3)
    assert report["policies"]["adapted"]["grounded_exact_match"]==1
    assert report["policies"]["adapted"]["negative_oracle_answer_rate"]==0
    assert "actual_local_token_fit_rate" not in report["policies"]["adapted"]
