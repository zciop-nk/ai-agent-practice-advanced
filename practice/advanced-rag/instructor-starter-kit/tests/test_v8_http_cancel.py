import asyncio
import httpx
import pytest
from scripts.query_stream import await_connected,StreamDisconnected

def test_http_transport_cancel_no_retry():
    async def exercise():
        started=asyncio.Event();cancelled=asyncio.Event();sent=[]
        async def handler(request):
            sent.append(request.url.path);started.set()
            try:await asyncio.sleep(60)
            finally:cancelled.set()
            return httpx.Response(200,json={"data":[]})
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler),base_url="https://fixture.invalid") as client:
            async def disconnected():return started.is_set()
            with pytest.raises(StreamDisconnected):
                await await_connected(client.post("/embeddings",json={"input":"fixture"}),disconnected,interval=.01)
            assert cancelled.is_set()
            assert sent==["/embeddings"]
    asyncio.run(exercise())
