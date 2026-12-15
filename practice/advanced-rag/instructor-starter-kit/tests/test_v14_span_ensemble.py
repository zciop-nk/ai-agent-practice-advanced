import pytest
from scripts.eval_v14_mrc_span import best_span,metrics
from scripts.local_pair_model import agreement_scores

def test_span_never_uses_question_or_special_token():
    got=best_span("서울 부산",[(0,0),(0,2),(0,2),(3,5),(0,0)],[None,0,1,1,None],[1,99,5,2,0],[1,99,6,1,0],0)
    assert got=={"start":0,"end":2,"text":"서울","margin":9.0}
    assert best_span("서울",[(0,0)],[None],[1],[1],0) is None

def test_abstention_wrong_answer_and_exact_are_separate():
    data=[{"negative":False,"margin":3,"exact":True},{"negative":False,"margin":-1,"exact":False},
          {"negative":False,"margin":2,"exact":False},{"negative":True,"margin":-3,"exact":False}]
    got=metrics(data,0)
    assert got["normalized_exact_match"]==got["false_abstention_rate"]==got["wrong_answer_rate"]==1/3
    assert got["negative_answer_rate"]==0

def test_agreement_cannot_hide_disagreement():
    a={"entailment":.95,"neutral":.03,"contradiction":.02}
    b={"entailment":.05,"neutral":.05,"contradiction":.90}
    got=agreement_scores([a],[b])[0]
    assert got["entailment"]==.05 and got["contradiction"]==.90
    with pytest.raises(ValueError):agreement_scores([a],[])
