from scripts.eval_v5_retrieval import metrics,evaluate
from scripts.personal_ranking import MODES

def test_metrics_known_ranking():
    ranked=[("b",1),("a",1),("a",1),("c",2)]
    got=metrics(ranked,{("a",1),("c",2)})
    assert got["hit"]==1
    assert got["recall"]==1
    assert got["precision"]==.5
    assert got["mrr"]==.5
    assert 0<got["ndcg"]<1

def test_negative_not_treated_as_recall_zero():
    got=metrics([("a",1)],[])
    assert got["returned_any"] is True
    assert got["recall"] is None

def test_all_policies_fixture_evaluation_is_offline():
    report=evaluate()
    assert report["external_calls"]==0
    assert set(report["policies"])==set(MODES)
    for item in report["policies"].values():
        assert len(item["cases"])==report["case_count"]
        assert all(0<=value<=1 for value in item["metrics"].values())
        assert 0<=item["negative_return_rate"]<=1


def test_promotion_gate_rejects_quality_regression():
    from scripts.eval_v5_retrieval import promotion_gate
    base={'metrics':dict(hit=1,recall=1,mrr=.8,ndcg=.8),'negative_return_rate':0}
    worse={'metrics':dict(hit=1,recall=.8,mrr=.8,ndcg=.8),'negative_return_rate':1}
    result=promotion_gate({'policies':{'vector':base,'candidate_hybrid':worse}})['candidate_hybrid']
    assert result['eligible_on_development_fixtures'] is False
    assert 'regressed_recall' in result['reasons']
    assert 'negative_return_regression_or_missing' in result['reasons']
    assert result['live_promotion_allowed'] is False


def test_promotion_gate_never_automatically_enables_live():
    from scripts.eval_v5_retrieval import promotion_gate
    base={'metrics':dict(hit=1,recall=1,mrr=.8,ndcg=.8),'negative_return_rate':0}
    result=promotion_gate({'policies':{'vector':base,'full_hybrid':base}})['full_hybrid']
    assert result['eligible_on_development_fixtures'] is True
    assert result['live_promotion_allowed'] is False
