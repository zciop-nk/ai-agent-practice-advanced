
import asyncio
from types import SimpleNamespace
from scripts.query_stream import await_connected,StreamDisconnected,async_stream_events

def test_disconnect_cancels_running_async_provider_await():
    async def scenario():
        cancelled=asyncio.Event()
        entered=asyncio.Event()
        async def provider():
            entered.set()
            try:await asyncio.sleep(10)
            finally:cancelled.set()
        async def disconnected():return entered.is_set()
        try:await await_connected(provider(),disconnected,interval=.001)
        except StreamDisconnected:pass
        else:raise AssertionError("expected disconnect")
        assert cancelled.is_set()
    asyncio.run(scenario())

def test_async_stream_never_releases_intermediate_answer():
    async def scenario():
        class Graph:
            async def astream(self,*args,**kwargs):
                yield {"route":"prevention"}
                yield {"route":"prevention","evidence":[{"content":"private evidence"}]}
                yield {"route":"prevention","answer":"final answer","verification_status":"PASSED"}
        async def connected():return False
        events=[x async for x in async_stream_events(SimpleNamespace(question="q",live=True),Graph(),lambda b,s,t:{"answer":s["answer"]},connected)]
        assert "private evidence" not in "".join(events)
        assert events[-1].startswith("event: result")
        assert sum("final answer" in x for x in events)==1
    asyncio.run(scenario())
