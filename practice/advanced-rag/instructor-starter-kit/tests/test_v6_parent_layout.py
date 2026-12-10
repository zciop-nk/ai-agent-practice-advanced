
from rag_quality_v4.chunking import build_bounded_parents,expand_parents_balanced,validate_alignment,coverage_report
from rag_quality_v4.layout import propose_grid
from agentic.verify import verify
from agentic.chains import AgentAnswer

def test_bounded_parent_exact_offsets_and_child_coverage():
    text="  "+"가나다 라마바. "*100+"  "
    rows,parents=build_bounded_parents([(1,text)],"sha","fixture",size=40,overlap=8,parent_size=100)
    assert coverage_report(rows,[(1,text)])[0]["coverage"]==1
    for child in rows:
        parent=parents[child["parent_id"]]
        assert validate_alignment(parent,text)
        assert len(parent["content"])<=100
        assert parent["content_start"]<=child["content_start"]<child["content_end"]<=parent["content_end"]

def test_balanced_parent_reserves_selected_children():
    a={"id":"a","source":"f","page":1,"content":"abc","parent_id":"p"}
    b={"id":"b","source":"f","page":2,"content":"def","parent_id":"q"}
    p={"id":"p","source":"f","page":1,"content":"abcdefgh"}
    q={"id":"q","source":"f","page":2,"content":"defghi"}
    result=expand_parents_balanced([a,b],[a,b],{"p":p,"q":q},max_chars=6)
    assert [x["id"] for x in result]==["a","b"]
    assert [x["selected_child_ids"] for x in result]==[["a"],["b"]]

def test_grid_candidate_preserves_native_ids_and_ambiguity():
    regions=[{"text":str(i),"bbox_pdf":box} for i,box in enumerate([[0,80,30,90],[100,100,130,110],[0,100,30,110],[100,80,130,90]])]
    got=propose_grid({"status":"OK","regions":regions})
    assert got["status"]=="GRID_CANDIDATE" and got["review_required"]
    assert [[x["region_index"] for x in row] for row in got["rows"]]==[[2,1],[0,3]]
    assert propose_grid({"status":"OK","regions":regions[:3]})["status"]=="REVIEW_REQUIRED"

def test_strict_agent_hidden_citation_rejected():
    cid="a"*64+":1:0"
    ans=AgentAnswer(decision="ANSWER",reason="fixture",answer="합성 자료 `[출처: "+cid+"]`",citations=[cid],unanswered=[])
    result=verify(ans,[{"id":cid,"text":"합성 자료","material":"synthetic"}],strict_markup=True)
    assert any(x["code"]=="UNSAFE_CITATION_MARKUP" for x in result["violations"])
