from scripts.legal_reference_review import evaluate,candidate,public_examples

def test_actual_public_reference_and_scope():
    result=evaluate()
    assert result["passed"]==len(result["cases"])==6
    assert result["promotion_allowed"] is False

def test_compound_article_not_truncated():
    _,q,first,pool,_=public_examples()[0]
    assert candidate("제43조의2 참조 기준",first,pool) is None
    assert candidate(q,[{**first[0],"content":first[0]["content"]+" 제14조에 따른"}],pool) is None
