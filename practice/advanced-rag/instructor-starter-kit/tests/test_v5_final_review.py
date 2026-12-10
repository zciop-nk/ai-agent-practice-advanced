import pytest
from scripts.answer_guard import check_quantities
from api.rag_lcel import RagAnswer, validate_sources
from scripts.personal_lexical import personal_terms, personal_bm25, count_term, term_pattern
from scripts.personal_ranking import select_personal

C="[출처: fixture]"
def check(text,source):
    check_quantities(text+" "+C,[{"id":"fixture","content":source}])

@pytest.mark.parametrize("answer,source",[
    ("+10도 이상","-10도 이하"),("10도 이상","10도 이하"),
    ("2m 초과","2m 이하"),("2~5m","2m 및 5m"),
    ("2m","2m 이하")])
def test_changed_constraints_rejected(answer,source):
    with pytest.raises(ValueError):
        check(answer,source)

@pytest.mark.parametrize("answer,source",[("-10도 이하","-10도 이하"),
    ("2~5m","2~5m"),("2m 이내","2m 이하"),("2m","2m")])
def test_original_constraints_accepted(answer,source):
    check(answer,source)

@pytest.mark.parametrize("answer",[C,"근거 있음 "+C+" 근거 없는 주장",
    "근거 없음. 다른 주장 "+C,"근거 있음 "+C+"\n- 무근거 주장",
    "> - \x60\x60\x60\n>   "+C+"\n>   \x60\x60\x60"])
def test_coverage_rejects(answer):
    with pytest.raises(ValueError):
        validate_sources(RagAnswer(decision="ANSWER",answer=answer,citations=["fixture"]),{"fixture"})

def test_coverage_table_and_heading():
    text="### 점검\n| 항목 | 내용 |\n| --- | --- |\n| 점검 | 확인 "+C+" |\n- 추가 확인 "+C
    validate_sources(RagAnswer(decision="ANSWER",answer=text,citations=["fixture"]),{"fixture"})

def test_exact_terms_preserve_codes_articles_and_bound_length():
    terms=personal_terms("VPN-01 제 10조 "+"x"*101+" 점검")
    assert "vpn-01" in terms and "제10조" in terms and "vpn" not in terms
    assert all(len(t)<=100 for t in terms)
    assert count_term("vpn-01","VPN-02 VPN-010 VPN-01")==1
    assert count_term("제10조","제 100조 제 10 조")==1
    assert term_pattern("ladder")=="ladder"

def test_exact_case_insensitive_lexical_and_candidate_ranking():
    docs=[{"id":"a","content":"VPN-02"},{"id":"b","content":"VPN-01"}]
    assert [d["id"] for _,d in personal_bm25(personal_terms("vpn-01"),docs)]==["b"]
    rows=[{**d,"source":"fixture.pdf","page":i+1,"rank":i+1,"query_index":0,"similarity":.1}
          for i,d in enumerate(docs)]
    assert [d["id"] for d in select_personal(rows,["VPN-01"],"candidate_hybrid_filtered")]==["b"]
