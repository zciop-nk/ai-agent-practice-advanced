"""PR14 follow-up: fail closed across evidence scope and keep async preparation cancellable."""
import asyncio
from threading import get_ident
import pytest
from api import index
from agentic.retrieval import SupabaseSearchBackend
from scripts.extractive_recovery import recover
from scripts import verified_answer_cache as cache

@pytest.mark.parametrize("keyword",["pg_trgm","bm25"])
def test_hybrid_rpc_rejects_out_of_scope_vector_even_without_keywords(monkeypatch,keyword):
    b=SupabaseSearchBackend.__new__(SupabaseSearchBackend)
    b.keyword=keyword;b._corpus={}
    monkeypatch.setattr(b,"_rpc",lambda *_:[{"id":"a","content":"교육","material":"synthetic","channel":"vector"}])
    with pytest.raises(ValueError,match="material scope mismatch"):
        b.search(None,[],4,["real"],keyword=False)

def test_lcel_duplicate_ids_rejected_before_budget(monkeypatch):
    monkeypatch.setenv("RAG_ANSWER_CHAIN","lcel")
    monkeypatch.setenv("RAG_LEAN_ANSWER","0")
    s={"question":"교육","evidence":[{"id":"a","content":"원문"},{"id":"a","content":"변조"}]}
    with pytest.raises(ValueError,match="duplicate evidence IDs"):
        index.answer_execution(s)

@pytest.mark.parametrize("extra",[{"material":"synthetic"},{"notice":"가상 교육 자료"}])
def test_post_generation_recovery_preserves_material_scope(extra):
    row={"id":"a","content":"교육 관리자 업무는 기록 확인이다.",**extra}
    s={"question":"교육 관리자 업무","evidence":[row]}
    assert recover(s) is None
    assert recover({**s,"evidence":[{"id":"a","content":row["content"]}],"verification_evidence":[row]}) is None

def test_cache_does_not_erase_prior_planner_http_calls(monkeypatch):
    monkeypatch.setattr(cache.CACHE,"get",lambda _:{"answer":"답","answer_status":"PARTIAL"})
    out=cache.cached_result(b"key",{"llm_calls":1},{"llm":1,"embedding":1},800,{})
    assert out["usage"]["llm_calls"]==1
    assert out["usage"]["http_requests"]=={"llm":1,"embedding":1}

def test_async_budget_preparation_off_event_loop(monkeypatch):
    from scripts import direct_excerpt
    thread=get_ident();seen=[]
    monkeypatch.setattr(direct_excerpt,"lookup",lambda _:None)
    def prepare(s):
        seen.append(get_ident())
        return {**s,"evidence":[]},800,{},{}
    monkeypatch.setattr(index,"answer_execution",prepare)
    s={"live":True,"question":"교육","evidence":[{"id":"a","content":"교육"}]}
    got=asyncio.run(index.async_specialist(s))
    assert got["answer_status"]=="ABSTAIN"
    assert seen and seen[0]!=thread
