from concurrent.futures import ThreadPoolExecutor
from threading import Event,Lock
from scripts.verified_answer_cache import AnswerCache
from scripts.personal_embedding_cache import EmbeddingCache
from scripts.query_context import contextual_question
from agentic.recovery import should_retry
from scripts.multihop import bridge_status

def test_cache_mutation_deletion_and_concurrent_reads():
    c=AnswerCache(limit=2,ttl=10)
    original={"question":"fixture","evidence":[{"id":"a","content":"old","version":1}]}
    k=c.key(original,800,{})
    c.put(k,{"answer":"old","answer_status":"ANSWER","verification_status":"PASSED","cited_source_ids":["a"]})
    def reader(_):
        v=c.get(k);v["cited_source_ids"].append("wrong")
        return c.get(k)["cited_source_ids"]
    with ThreadPoolExecutor(max_workers=8) as pool:assert all(v==["a"] for v in pool.map(reader,range(32)))
    assert c.get(c.key({**original,"evidence":[]},800,{})) is None
    assert c.get(c.key({**original,"evidence":[{"id":"a","content":"new","version":2}]},800,{})) is None
    c.put(b"empty",{"answer":"","answer_status":"ANSWER","verification_status":"PASSED","cited_source_ids":["a"]})
    assert c.get(b"empty") is None

def test_concurrent_overlapping_embedding_batches_are_deduplicated():
    c=EmbeddingCache()
    entered=Event();release=Event();lock=Lock();counts={}
    v=[1.0]+[0.0]*1535
    def fetch(queries):
        with lock:
            for q in queries:counts[q]=counts.get(q,0)+1
        if "a" in queries:
            entered.set()
            assert release.wait(3)
        return [v for _ in queries]
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(c.resolve,["a","b"],("scope",),fetch)
        assert entered.wait(3)
        b=pool.submit(c.resolve,["b","c"],("scope",),fetch)
        release.set()
        assert a.result(timeout=5)[0]==[v,v]
        assert b.result(timeout=5)[0]==[v,v]
    assert counts=={"a":1,"b":1,"c":1}

def test_topic_shift_and_transient_recovery_cases():
    assert contextual_question("VPN-03 점검 대상은?","VPN-01과 VPN-02 점검 대상")=="VPN-03 점검 대상은?"
    assert not should_retry({"status":"OK"},"질문","질문")
    assert not should_retry({"status":"FAILED","error":{"retryable":False}},"질문","질문")
    assert should_retry({"status":"FAILED","error":{"retryable":True}},"질문","질문")
    assert not should_retry({"status":"EMPTY"},"질문","질문")
