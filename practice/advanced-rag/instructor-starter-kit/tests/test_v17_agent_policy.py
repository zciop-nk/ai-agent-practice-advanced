"""Actual LangGraph with local delayed search and intercepted SDK, no provider."""
import threading
import time
from dataclasses import replace
from agentic.harness import Limits
from agentic.retrieval import LocalSearchBackend,LocalHashEmbeddings
from tests.agent_helpers import CORPUS,Upstream,chunk_id,service
from tests.offline_helpers import offline
from scripts.eval_v17_span_agreement import fresh_rows,evaluate

QUESTION="사다리 설치 각도는 몇 도이고, 화기 작업 중 화재 감시자는 몇 명인가요?"
def answer():
    a,b=chunk_id("dev-ladder",1),chunk_id("dev-hotwork",2)
    return {"decision":"ANSWER","reason":"ok","answer":f"사다리 각도는 75도다 [출처: {a}] 화재 감시자는 1명이다 합성 교육 자료다 [출처: {b}]","citations":[a,b],"unanswered":[]}

def test_bounded_parallel_graph_same_result(tmp_path,monkeypatch):
    class Delayed(LocalSearchBackend):
        def __init__(self):
            super().__init__(CORPUS,LocalHashEmbeddings(1536))
            self.lock=threading.Lock();self.active=0;self.peak=0
        def search(self,*a,**kw):
            with self.lock:self.active+=1;self.peak=max(self.active,self.peak)
            try:
                time.sleep(.08)
                return super().search(*a,**kw)
            finally:
                with self.lock:self.active-=1
    results=[]
    for n in (1,2):
        monkeypatch.setenv("AGENT_MAX_CONCURRENCY",str(n))
        backend=Delayed();up=Upstream([answer()])
        svc=service(str(tmp_path/f"run-{n}.db"),up,backend=backend)
        t=time.perf_counter();r=svc.start(QUESTION,"a"*32);ms=(time.perf_counter()-t)*1000
        assert r["status"]=="DONE" and r["decision"]=="ANSWER"
        assert len(up.emb_req)==len(up.chat_req)==1 and backend.peak==n
        results.append((r["answer"],set(r["citations"]),ms))
    assert results[0][:2]==results[1][:2]
    print("V17_AGENT_PAIRED_MS",results[0][2],results[1][2])

def test_targeted_recovery_uses_only_failed_task(tmp_path,monkeypatch):
    monkeypatch.setenv("AGENT_TARGETED_RECOVERY","1")
    class Flaky(LocalSearchBackend):
        def __init__(self):
            super().__init__(CORPUS,LocalHashEmbeddings(1536));self.failed=False
        def search(self,vector,terms,*a,**kw):
            if "감시자" in terms and not self.failed:
                self.failed=True
                raise RuntimeError("transient fixture")
            return super().search(vector,terms,*a,**kw)
    up=Upstream([answer()])
    svc=service(str(tmp_path/"recover.db"),up,backend=Flaky())
    r=svc.start(QUESTION,"a"*32)
    assert r["status"]=="DONE" and r["decision"]=="ANSWER"
    assert {s["task_id"]:s["status"] for s in r["subagents"]}=={"t1":"OK","t2":"FAILED","t2-r":"OK"}
    assert len(up.emb_req)==len(up.chat_req)==1
    assert "75도" in r["answer"] and "1명" in r["answer"]

def test_span_identity_not_just_matching_text():
    rows=[{"guid":str(i),"is_impossible":i%2==0} for i in range(200)]
    assert len(fresh_rows(rows))==48
    data=[{"context":"서울 서울","answers":{"text":["서울"],"answer_start":[0]},"is_impossible":False},
          {"context":"서울 서울","answers":{"text":[],"answer_start":[]},"is_impossible":True}]
    a={"text":"서울","start":0,"end":2,"margin":12}
    b={"text":"서울","start":3,"end":5,"margin":12}
    got=evaluate(data,[a,a],[a,b])
    assert got["both_same_span"]["normalized_exact_match"]==1
    assert got["both_same_span"]["negative_answer_rate"]==0
