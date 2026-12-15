"""Scoped corpus regression and exact ranking work reduction."""
from agentic.retrieval import SupabaseSearchBackend,bm25_rank
from scripts import personal_ranking as ranking
import pytest

def make_backend(monkeypatch, *, wrong=False):
    b=SupabaseSearchBackend.__new__(SupabaseSearchBackend)
    b.keyword="bm25";b._corpus={}
    calls=[]
    def rpc(name,args):
        if name=="poc_match_hybrid":return []
        calls.append(args["p_materials"])
        rows=[{"id":"a","content":"안전 교육","material":"real"},{"id":"b","content":"안전 교육","material":"synthetic"}]
        return rows if wrong or args["p_materials"] is None else [r for r in rows if r["material"] in args["p_materials"]]
    monkeypatch.setattr(b,"_rpc",rpc)
    return b,calls

def test_keyword_scope_cache_isolation(monkeypatch):
    b,calls=make_backend(monkeypatch)
    assert len(b.search(None,["안전"],4))==2
    assert [r["id"] for r in b.search(None,["안전"],4,["real"])]==["a"]
    assert [r["id"] for r in b.search(None,["안전"],4,["synthetic"])]==["b"]
    assert b.search(None,["안전"],4,[])==[]
    assert [r["id"] for r in b.search(None,["안전"],4,["real"])]==["a"]
    assert calls==[None,["real"],["synthetic"],[]]

def test_scope_rejects_rpc_leak(monkeypatch):
    b,_=make_backend(monkeypatch,wrong=True)
    with pytest.raises(ValueError,match="scope mismatch"):
        b.search(None,["안전"],4,["real"])

def test_bm25_idf_computed_once_per_term(monkeypatch):
    import agentic.retrieval as r
    old=r.math.log;calls=[]
    def log(x):
        calls.append(x)
        return old(x)
    monkeypatch.setattr(r.math,"log",log)
    docs=[{"id":str(i),"content":"안전 교육"} for i in range(5)]
    ranked=bm25_rank(["안전","교육"],docs)
    assert len(calls)==2 and [d["id"] for _,d in ranked]==list("01234")
    assert len({s for s,_ in ranked})==1

def test_personal_fuse_does_not_repeat_term_matching(monkeypatch):
    calls=[];old=ranking.count_term
    def count(t,text):
        calls.append((t,text))
        return old(t,text)
    monkeypatch.setattr(ranking,"count_term",count)
    rows=[{"id":"a","content":"안전 교육","channel":"vector","rank":1,"similarity":.9},{"id":"b","content":"교육 자료","channel":"vector","rank":2,"similarity":.8}]
    out=ranking.personal_fuse(rows,["안전","교육"])
    assert len(calls)==4 and out[0]["id"]=="a" and out[0]["coverage"]==1
