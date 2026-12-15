from scripts.context_window_review import qa_window,fill_review_budget
from scripts.eval_v28_retrieved_qa import ranked_candidates
from scripts.direct_excerpt import lookup

def test_budget_fill_preserves_first_literal_and_full_estimate():
    rows=[{"id":"a","source":"s","content":"가"*250+"정답"+"나"*250},{"id":"b","source":"t","content":"다"*200+"추가"+"라"*200}]
    pred={"rank":1,"start":250,"end":252,"text":"정답"}
    other={"rank":2,"start":200,"end":202,"text":"추가"}
    base=qa_window(rows,pred)
    estimate=lambda q,rs:100+sum(len(r["content"]) for r in rs)
    got=fill_review_budget("질문",rows,pred,[pred,other],estimate,limit=550)
    assert base[0]["content"] in got[0]["content"] and estimate("질문",got)<=550
    assert all(r["content"] in next(x["content"] for x in rows if x["id"]==r["id"]) for r in got)
    assert fill_review_budget("질문",rows,pred,[other],estimate,limit=100)==base

def test_ranked_candidates_reuse_cache_and_rank_prior():
    rows=[{"id":"a","source":"s","content":"서울"},{"id":"b","source":"t","content":"부산"}]
    calls=[]
    def score(q,t):
        calls.append(t)
        return {"start":0,"end":2,"text":t,"margin":10 if t=="서울" else 11}
    cache={}
    assert [p["rank"] for p in ranked_candidates("q",rows,score,cache,rank_penalty=2)]==[1,2]
    assert [p["rank"] for p in ranked_candidates("q",rows,score,cache)]==[2,1] and len(calls)==2

def test_direct_excerpt_does_not_bypass_fictional_scope(monkeypatch):
    monkeypatch.setenv("RAG_DIRECT_EXCERPT","1")
    monkeypatch.setenv("RAG_ANSWER_CHAIN","lcel")
    monkeypatch.setenv("RAG_GROUNDING_MODE","extractive")
    s={"live":True,"question":"VPN-01 원문 보여줘","evidence":[{"id":"a","source":"f","page":1,"content":"VPN-01 확인 기록을 제출한다.","material":"synthetic"}]}
    assert lookup(s) is None
