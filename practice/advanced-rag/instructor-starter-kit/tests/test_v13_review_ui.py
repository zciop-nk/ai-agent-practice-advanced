from rag_quality_v4.review_candidates import review_window
from rag_quality_v4.runtime import query

def test_review_candidate_never_promoted_or_counted_as_verified_answer():
    rows=[{"id":"a","source":"fixture","page":1,"content":"교육 기록 담당은 관리자이다. 보관 장소는 서랍이다. 별도 자료가 있다."}]
    q="교육 기록 담당은 누구?"
    old=query(q,rows)
    new=query(q,rows,review_candidates=True,review_windows=True)
    assert new["decision"]==old["decision"]
    assert new["sources"]==old["sources"]
    assert all(t.get("review_candidate",{}).get("status","REVIEW_ONLY")=="REVIEW_ONLY" for t in new["tasks"])
    low=review_window(q,rows,min_score=.2)
    high=review_window(q,rows,min_score=1)
    assert low and low["excerpt"] in rows[0]["content"]
    assert high is None or high["coverage"]==1
