from scripts.eval_learned_ranker import train_ranker,pick,targets,feature_rows,split
import pytest

def test_listwise_training_recovers_rank_and_abstains():
    # First feature distinguishes abstention, second feature distinguishes useful candidates.
    examples=[([[1.,0.],[0.,1.],[0.,-1.]],[1]),([[1.,0.],[0.,-1.]],[0])]*12
    w=train_ranker(examples)
    assert pick(w,examples[0][0],[{"text":"correct"},{"text":"wrong"}])["text"]=="correct"
    assert pick(w,examples[1][0],[{"text":"wrong"}]) is None

def test_targets_only_exact_with_source_and_no_gold_abstains():
    c={"source":"a","gold":["서울"],"negative":False}
    candidates=[{"source":"b","text":"서울"},{"source":"a","text":"서울시"},{"source":"a","text":"서울"}]
    assert targets(c,candidates)==[3]
    assert targets(c,candidates[:2])==[0]
    assert targets({**c,"negative":True},candidates)==[0]

def test_features_match_null_and_candidate_dimensions():
    p={"source":"a","rank":1,"text":"서울","margin":5,"start":0,"end":2}
    rows=feature_rows("수도는 어디인가", [p], [p], [{**p,"context":"서울은 수도이다.","primary_margin":5}])
    assert len(rows)==2 and len(rows[0])==len(rows[1])==18
    assert rows[0][0]==1 and rows[1][0]==0 and rows[1][1:3]==[1,1]

def test_split_rejects_context_overlap(monkeypatch):
    monkeypatch.setattr("scripts.eval_learned_ranker.document_holdout",lambda *a,**k:[{"context":"같은 문서"}])
    with pytest.raises(ValueError,match="overlapping"):split([])

def test_deterministic_training_and_minimum_gap():
    examples=[([[1.,0.],[0.,1.]],[1]),([[1.,0.],[0.,-1.]],[0])]
    w=train_ranker(examples)
    assert w==train_ranker(examples)
    assert pick(w,[[1.,0.],[0.,1.]],[{"text":"답"}],min_gap=100) is None
