import pytest
from scripts.personal_ranking import select_personal
from scripts.evidence import select_evidence

def row(id, rank, content, similarity, q=0):
    return {"id":id,"rank":rank,"query_index":q,"source":"fixture.pdf",
            "page":rank,"content":content,"similarity":similarity}

def test_vector_preserves_exact_baseline():
    rows=[row("a",1,"unrelated text",.1),row("b",2,"ladder inspection",.2)]
    assert select_personal(rows,["ladder"],"vector")==select_evidence(rows,1)

def test_candidate_lexical_reranks_without_new_sources():
    rows=[row("a",1,"unrelated text",.2),row("b",2,"ladder inspection",.21)]
    out=select_personal(rows,["ladder"],"candidate_hybrid")
    assert out[0]["id"]=="b"
    assert {x["id"] for x in out}=={"a","b"}

def test_filtered_weak_candidates_are_withheld():
    rows=[row("a",1,"unrelated text",.1),row("b",2,"ladder inspection",.12)]
    assert [x["id"] for x in select_personal(rows,["ladder"],"candidate_hybrid_filtered")]==["b"]

def test_composite_parts_and_deduplication():
    rows=[row("a",1,"ladder inspection",.5,1),row("b",1,"noise inspection",.5,2),
          row("a",1,"ladder inspection",.5,0),row("c",2,"another ladder inspection",.5,0)]
    result=select_personal(rows,["all","ladder","noise"],"candidate_hybrid")
    assert [x["id"] for x in result[:2]]==["a","b"]
    assert {x["id"] for x in result}=={"a","b","c"}

def test_invalid_mode_fails_closed():
    with pytest.raises(ValueError):
        select_personal([],["q"],"unknown")
