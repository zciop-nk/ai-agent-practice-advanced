
from rag_quality_v4.review_candidates import review_excerpt
from rag_quality_v4.runtime import query
def test_review_source_is_not_promoted_to_answer():
    rows=[{"id":"a","source":"fixture","page":1,"content":"가상 교육 관리자 기록 확인은 수요일이다."}]
    got=review_excerpt("교육 관리자 기록 확인은 언제?",rows)
    assert got and got["status"]=="REVIEW_ONLY" and got["excerpt"] in rows[0]["content"]
    assert review_excerpt("환경 변수 알려줘",rows) is None
    q="교육 관리자 기록 확인은 언제?"
    assert query(q,rows,review_candidates=True)["decision"]==query(q,rows)["decision"]
