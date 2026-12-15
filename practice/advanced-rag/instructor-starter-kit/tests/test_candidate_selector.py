from scripts.eval_candidate_selector import collect_candidates,pack,choose,ceiling,evaluate
import pytest

def fixtures():
    rows=[{"id":"a","number":1,"source":"a","content":"서울은 수도이다."},{"id":"b","number":2,"source":"b","content":"부산은 항구이다."}]
    primary=[{"rank":1,"source":"a","text":"서울은","start":0,"end":3,"margin":5,
              "alternatives":[{"text":"서울은","start":0,"end":3,"margin":5},{"text":"서울","start":0,"end":2,"margin":4}]}]
    korean=[{"rank":2,"source":"b","text":"부산","start":0,"end":2,"margin":15}]
    return rows,primary,korean

def test_candidate_diversity_and_exact_ceiling():
    rows,a,b=fixtures()
    c=collect_candidates(rows,a,b)
    assert [x["text"] for x in c]==["서울은","부산","서울"]
    assert ceiling({"source":"a","gold":["서울"]},c)
    assert not ceiling({"source":"b","gold":["서울"]},c)
    assert c[1]["primary_margin"] is None

def test_selector_budget_and_gate():
    rows,a,b=fixtures()
    count=lambda q,options:20+sum(len(x["evidence"]) for x in options)
    packed=pack("질문",collect_candidates(rows,a,b),count)
    assert count("질문",packed)+1<=800
    assert choose([0,1,8,4],packed)["answer"]=="부산"
    assert choose([0,1,8,4],packed,threshold=0)["answer"]=="서울"
    assert choose([0,1,8,4],packed,threshold=10)["status"]=="ABSTAIN"

def test_invalid_source_and_nonfinite_score_fail_closed():
    rows,a,b=fixtures()
    with pytest.raises(ValueError):collect_candidates(rows,a,[{**b[0],"source":"wrong"}])
    with pytest.raises(ValueError):choose([float("nan")],[])

def test_fake_end_to_end_gives_paired_baseline_and_token_scope():
    rows,_,_=fixtures()
    cases=[{"id":"p","negative":False,"question":"수도","source":"a","gold":["서울"],"rows":rows,"retrieval_ms":1},
           {"id":"n","negative":True,"question":"없는 질문","source":"a","gold":[],"rows":rows,"retrieval_ms":0}]
    def scorer(q,text):
        return {"start":0,"end":2,"text":text[:2],"margin":5 if q=="수도" else -2}
    class Fake:
        def count(self,q,options):return 50+sum(len(x["evidence"]) for x in options)
        def scores(self,q,options):
            return ([0]+[9 if x["text"]=="서울" else -1 for x in options] if q=="수도" else [9]+[0]*len(options),
                    self.count(q,options),1)
    report=evaluate(cases,scorer,scorer,Fake())
    assert report["candidate_exact_ceiling"]["packed_candidates"]==1
    assert report["policies"]["selector"]["grounded_exact_match"]==1
    assert report["policies"]["selector"]["negative_oracle_answer_rate"]==0
    assert "actual_local_token_fit_rate" not in report["policies"]["primary"]
