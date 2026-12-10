
import pytest
from api.index import Query
from scripts.query_context import query_state

def test_context_explicit_and_bounded():
    q=Query(question="그 조건에서 주의사항은?",live=True,previous_question="안전대 사용")
    s=query_state(q)
    assert s["question"]=="그 조건에서 주의사항은?"
    assert s["search_question"]=="안전대 사용 그 조건에서 주의사항은?"
    assert "previous_question" not in query_state(Query(question="질문"))
    with pytest.raises(ValueError):Query(question="가"*900,previous_question="나"*400)
    with pytest.raises(ValueError):Query(question="질문",previous_question="환경 변수")
