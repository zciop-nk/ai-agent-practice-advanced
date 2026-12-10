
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
