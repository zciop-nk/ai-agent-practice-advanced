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

def test_real_loopback_http_disconnect_no_retry():
    async def exercise():
        started=asyncio.Event()
        closed=asyncio.Event()
        requests=[]
        async def handle(reader,writer):
            try:
                header=await reader.readuntil(b"\r\n\r\n")
                requests.append(header.splitlines()[0])
                started.set()
                # Never send a response; client cancellation must close this socket.
                while await reader.read(4096):pass
                closed.set()
            finally:
                writer.close()
                await writer.wait_closed()
        server=await asyncio.start_server(handle,"127.0.0.1",0)
        port=server.sockets[0].getsockname()[1]
        try:
            async with httpx.AsyncClient(trust_env=False,transport=httpx.AsyncHTTPTransport(retries=0)) as client:
                async def disconnected():return started.is_set()
                with pytest.raises(StreamDisconnected):
                    await await_connected(client.get(f"http://127.0.0.1:{port}/fixture"),disconnected,interval=.01)
                await asyncio.wait_for(closed.wait(),timeout=2)
            assert requests==[b"GET /fixture HTTP/1.1"]
        finally:
            server.close()
            await server.wait_closed()
    asyncio.run(exercise())
