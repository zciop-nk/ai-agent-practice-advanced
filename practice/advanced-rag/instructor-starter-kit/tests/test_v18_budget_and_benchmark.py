from scripts.answer_budget import prepare
from scripts.v6_local_benchmark import run
from scripts.eval_v10_live_compare import indexed
import pytest
import urllib.error

def test_selected_protected_row_not_silently_dropped(monkeypatch):
    monkeypatch.setenv("RAG_COMPACT_ANSWER","1")
    monkeypatch.setenv("RAG_ADAPTIVE_ANSWER","1")
    s={"question":"VPN-01 오류코드","evidence":[{"id":"a","content":"a"*3000},{"id":"b","content":"다만 예외 조건 "+("b"*1000)}]}
    out,_,stats=prepare(s,2000)
    assert out["evidence"]==[] and stats["protected_context_held"]

def test_benchmark_stop_does_not_send_remaining_requests():
    class Fail:
        calls=0
        def open(self,req,timeout):
            self.calls+=1
            raise urllib.error.HTTPError(req.full_url,503,"fixture",{},None)
    op=Fail()
    cases=[{"id":"a","question":"a"},{"id":"b","question":"b"}]
    report=run(cases,live=True,token="fixture",opener=op,stop_on_error=True)
    assert op.calls==1 and report["planned_requests"]==2 and report["requests"]==1 and report["complete"] is False
    with pytest.raises(ValueError):indexed(report)
