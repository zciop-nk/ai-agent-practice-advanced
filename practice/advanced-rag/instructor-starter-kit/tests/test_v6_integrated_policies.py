
from unittest.mock import Mock
from agentic.semantic_gate import apply_semantic_gate
from agentic.chains import AgentAnswer
from rag_quality_v4.layout import classify_layout_candidate
from scripts.eval_relevance_sweep import sweep
from scripts.eval_v6_challenge import corpus,CASES

def test_ruling_geometry_distinguishes_only_review_candidate():
    boxes=[[0,100,30,110],[100,100,130,110],[0,80,30,90],[100,80,130,90]]
    page={"status":"OK","regions":[{"text":str(i),"bbox_pdf":b} for i,b in enumerate(boxes)]}
    assert classify_layout_candidate(page)["kind"]=="ALIGNED_GRID_OR_COLUMNS"
    assert classify_layout_candidate(page,ruling_lines=[[0,95,130,95]])["kind"]=="ALIGNED_GRID_OR_COLUMNS"
    result=classify_layout_candidate(page,ruling_lines=[[0,95,130,95],[60,80,60,110]])
    assert result["kind"]=="RULED_TABLE_CANDIDATE" and result["review_required"]

def test_agent_nli_rejects_and_preserves_existing_gate():
    cid="a"*64+":1:0"
    answer=AgentAnswer(decision="ANSWER",reason="fixture",answer="점검한다. [출처: "+cid+"]",citations=[cid],unanswered=[])
    evidence=[{"id":cid,"text":"점검하지 않는다.","material":"real"}]
    base={"passed":True,"hard":False,"violations":[],"feedback":[]}
    scorer=Mock(return_value=[{"entailment":.01,"neutral":.01,"contradiction":.98}])
    got=apply_semantic_gate(answer,evidence,base,scorer)
    assert not got["passed"] and got["semantic_status"]=="REJECTED"
    assert not got["hard"] and len(got["feedback"])==1
    assert base["passed"]
    failed={**base,"passed":False}
    assert apply_semantic_gate(answer,evidence,failed,scorer)==failed
    scorer.assert_called_once()

def test_challenge_sweep_has_nine_unpromoted_candidates():
    result=sweep(corpus(),CASES)
    assert len(result["results"])==9
    assert all(not x["promotion_gate"]["live_promotion_allowed"] for x in result["results"])
