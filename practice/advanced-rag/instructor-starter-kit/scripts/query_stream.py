
"""Progress-only SSE adapter. Each iteration advances one graph stage.

Disconnect stops consumption at the next stage boundary; synchronous provider
calls already running are not forcibly interrupted. No partial answers or raw
graph state are transmitted. No retry.
"""
import json
from scripts.query_context import query_state
from time import perf_counter
import uuid
import logging
log=logging.getLogger("instructor_poc")

def event(name,data):
    return "event: "+name+"\ndata: "+json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n\n"

def stream_events(body,graph,format_result):
    started=perf_counter()
    iterator=None
    try:
        yield event("progress",{"stage":"accepted"})
        iterator=graph.stream(query_state(body),
                              config={"recursion_limit":8},stream_mode="values")
        final=None
        previous=None
        for state in iterator:
            final=state
            stage=("answer_validated" if state.get("verification_status")=="PASSED" else "answer_ready") if "answer" in state else "retrieved" if "evidence" in state else "routed" if "route" in state else None
            if stage and stage!=previous:
                previous=stage
                yield event("progress",{"stage":stage})
        if final is None or "answer" not in final:
            raise ValueError("missing final graph state")
        yield event("result",format_result(body,final,started))
    except Exception as exc:
        trace=uuid.uuid4().hex
        log.error("trace=%s status=STREAM_ERROR error_type=%s",trace,type(exc).__name__)
        yield event("error",{"code":"QUERY_FAILED","trace_id":trace})
    finally:
        if iterator is not None:
            iterator.close()

class StreamDisconnected(Exception):
    pass

async def await_connected(awaitable,disconnected,interval=.2,deadline=None):
    """연결 종료를 감지하면 진행 중인 비동기 await를 취소한다."""
    import asyncio
    task=asyncio.ensure_future(awaitable)
    try:
        while True:
            done,_=await asyncio.wait({task},timeout=interval)
            if await disconnected():raise StreamDisconnected()
            if deadline is not None and perf_counter()>=deadline:raise TimeoutError("query deadline")
            if done:return task.result()
    finally:
        if not task.done():task.cancel()
        # Always consume completion/errors. Cancellation never becomes a paid retry.
        await asyncio.gather(task,return_exceptions=True)

async def async_stream_events(body,graph,format_result,disconnected,deadline_seconds=90):
    """비동기 LangGraph 단계 전송. 공급자 측 실행/비용 중단 보장은 아니다."""
    started=perf_counter();iterator=None
    try:
        if await disconnected():return
        yield event("progress",{"stage":"accepted"})
        iterator=graph.astream(query_state(body),config={"recursion_limit":8},stream_mode="values")
        final=None;previous=None
        while True:
            try:state=await await_connected(anext(iterator),disconnected,deadline=started+deadline_seconds)
            except StopAsyncIteration:break
            final=state
            stage=("answer_validated" if state.get("verification_status")=="PASSED" else "answer_ready") if "answer" in state else "retrieved" if "evidence" in state else "routed" if "route" in state else None
            if stage and stage!=previous:
                previous=stage
                yield event("progress",{"stage":stage})
        if final is None or "answer" not in final:raise ValueError("missing final graph state")
        if not await disconnected():yield event("result",format_result(body,final,started))
    except StreamDisconnected:
        return
    except TimeoutError:
        yield event("error",{"code":"QUERY_TIMEOUT","trace_id":uuid.uuid4().hex})
    except Exception as exc:
        trace=uuid.uuid4().hex
        log.error("trace=%s status=ASYNC_STREAM_ERROR error_type=%s",trace,type(exc).__name__)
        yield event("error",{"code":"QUERY_FAILED","trace_id":trace})
    finally:
        if iterator is not None:await iterator.aclose()
