from scripts.eval_v14_mrc_span import best_span,top_spans
from scripts.eval_large_reader import fuse,evaluate

def test_repeated_token_offsets_use_highest_scoring_interval():
    context="서울 부산"
    offsets=[(0,0),(0,2),(0,2),(3,5)]
    sequences=[None,1,1,1]
    starts=[0,1,9,4];ends=[0,1,9,4]
    out=top_spans(context,offsets,sequences,starts,ends,0,limit=3)
    assert out[0]==best_span(context,offsets,sequences,starts,ends,0)
    assert out[0]["text"]=="서울" and out[0]["margin"]==18
    assert len({(x["start"],x["end"]) for x in out})==len(out)

def test_fusion_requires_answerability_gate_and_does_not_mix_logits():
    a={"source":"a","rank":1,"text":"서울","start":0,"end":2,"margin":3}
    b={**a,"margin":-1}
    d={**a,"margin":20}
    wrong={"source":"b","rank":2,"text":"부산","start":0,"end":2,"margin":999}
    assert fuse(([a],[b,wrong],[d]))["source"]=="a"
    assert fuse(([{**a,"margin":-5}],[b],[{**d,"margin":-5}])) is None

def test_large_reader_evaluation_distinguishes_ceiling_and_selection():
    a={"source":"a","rank":1,"text":"서울","start":0,"end":2,"margin":3}
    b={**a,"margin":-3}
    rows=[{"id":"a","source":"a","content":"서울 부산"}]
    cases=[{"id":"p","negative":False,"source":"a","gold":["서울"],"rows":rows,"retrieval_ms":1},
           {"id":"n","negative":True,"source":"a","gold":[],"rows":rows,"retrieval_ms":1}]
    records=[[([a],1),([b],1)] for _ in range(3)]
    report=evaluate(cases,records)
    assert report["candidate_exact_ceiling"]["union"]==1
    assert report["policies"]["large"]["grounded_exact_match"]==1
    assert report["policies"]["large"]["negative_oracle_answer_rate"]==0
    assert "actual_local_token_fit_rate" not in report["policies"]["large"]
