from scripts.eval_v16_policy_grid import grid,chunk_grid
from scripts.eval_v6_challenge import corpus,CASES
from scripts.answer_budget import extract_window

def test_policy_grid_includes_all_failures_and_same_cases():
    result=grid(corpus(),CASES)
    assert len(result)==32
    assert all(len(x["items"])==len(CASES) and x["promotion_allowed"] is False for x in result.values())
    assert result["keyword:k4:rewrite0"]["mean_vector_searches"]==0
    assert result["vector:k4:rewrite0"]["mean_keyword_searches"]==0

def test_all_chunk_strategies_preserve_exact_offsets():
    result=chunk_grid()
    assert len(result)==24
    assert all(x["coverage"]==1 and x["promotion_allowed"] is False for x in result.values())

def test_older_window_also_preserves_numeric_and_english_conditions():
    text="교육 기록 확인은 수요일이다. "+"별도 기록을 보관한다. "*50
    for suffix in (" 예외 수량 3개."," Not applicable unless authorized."):
        assert extract_window("교육 기록 확인",{"content":text+suffix})==text+suffix
