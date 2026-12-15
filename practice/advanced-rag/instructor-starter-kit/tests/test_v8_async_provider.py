
import asyncio
import pytest
from scripts.query_stream import await_connected
from scripts.async_personal import validate_configuration,once

def test_deadline_cancels_without_retry():
    async def go():
        stopped=asyncio.Event()
        async def call():
            try:await asyncio.sleep(10)
            finally:stopped.set()
        async def connected():return False
        from time import perf_counter
        with pytest.raises(TimeoutError):
            await await_connected(call(),connected,interval=.001,deadline=perf_counter()+.005)
        assert stopped.is_set()
    asyncio.run(go())

def test_incompatible_async_configuration_rejected_before_provider(monkeypatch):
    monkeypatch.setenv("RAG_DB_BACKEND","postgres")
    monkeypatch.setenv("RAG_LIVE_ASYNC_CHAT","1")
    monkeypatch.setenv("RAG_PERSONAL_EMBED_CACHE","1")
    with pytest.raises(ValueError,match="incompatible"):validate_configuration()

def test_embedding_only_once_and_passed_to_read_path(monkeypatch):
    from scripts import async_personal,personal_postgres
    from api import index
    called=[]
    monkeypatch.setattr(personal_postgres,"preflight",lambda:called.append("preflight"))
    async def fake(q):
        called.append("embed")
        return q,[[1.0]],1.0,{"embedding":1}
    monkeypatch.setattr(async_personal,"fetch_embeddings",fake)
    def read(s,**kwargs):
        called.append("read")
        assert kwargs["supplied_embedding"][3]=={"embedding":1}
        return {"evidence":[],"usage":{}}
    monkeypatch.setattr(index,"_retrieve_personal_once",read)
    asyncio.run(once({"question":"안전모","live":True}))
    assert called==["preflight","embed","read"]
