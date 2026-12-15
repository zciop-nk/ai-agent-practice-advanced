"""Bounded local API benchmark. Default MOCK; --live explicitly permits paid calls.

Reports counts/status/timings only. Never prints tokens, answer text, questions,
source IDs, provider error bodies or private document names. No retries/redirects.
"""
import argparse
import hashlib
import hmac
import json
import os
import re
import time
import urllib.request
import urllib.error
from pathlib import Path
from statistics import mean
from dotenv import dotenv_values

DEFAULT=[
    {"id":"regulation","question":"법령","expected_status":"ABSTAIN"},
    {"id":"supported","question":"안전대 사용 시 주의사항은 무엇인가요?","expected_status":"ANSWER"},
]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def load_cases(path):
    cases=json.loads(path.read_text(encoding="utf-8")) if path else DEFAULT
    if not isinstance(cases,list) or not 1<=len(cases)<=4:
        raise ValueError("case list must contain 1..4 items")
    seen=set()
    for case in cases:
        if not isinstance(case,dict) or set(case)-{"id","question","expected_status","expected_facts","forbidden_facts","expected_pages"}:
            raise ValueError("invalid case fields")
        ident=case.get("id")
        q=case.get("question")
        if not isinstance(ident,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}",ident) or ident in seen:
            raise ValueError("invalid case identifier")
        if not isinstance(q,str) or not 1<=len(q.strip())<=1000:
            raise ValueError("invalid question length")
        if case.get("expected_status") not in (None,"ANSWER","PARTIAL","ABSTAIN"):
            raise ValueError("invalid expected status")
        for key in ("expected_facts","forbidden_facts"):
            items=case.get(key,[])
            if not isinstance(items,list) or len(items)>10 or any(not isinstance(x,str) or not x.strip() or len(x)>200 for x in items):
                raise ValueError("invalid fact rubric")
        pages=case.get("expected_pages",[])
        if not isinstance(pages,list) or len(pages)>10 or any(not isinstance(x,dict) or set(x)!={"source","page"} or not isinstance(x["source"],str) or not x["source"] or len(x["source"])>300 or type(x["page"]) is not int or x["page"]<1 for x in pages):
            raise ValueError("invalid page rubric")
        seen.add(ident)
    return cases

def number(value):
    return value if type(value) in (int,float) and 0<=value<1e12 else None

def case_fingerprint(case,token):
    # Same local auth secret, same exact question/rubric. No raw question, facts or names exported.
    raw=json.dumps(case,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
    return hmac.new(token.encode(),b"rag-live-case-v1\\0"+raw,hashlib.sha256).hexdigest()

def summarize(body,case,live):
    usage=body.get("usage") or {}
    sources=body.get("sources") or []
    cited=body.get("cited_source_ids")
    status=body.get("answer_status")
    allowed={s.get("id") for s in sources if isinstance(s,dict) and isinstance(s.get("id"),str)}
    valid=(all(isinstance(x,str) and x in allowed for x in cited) and len(cited)==len(set(cited))) if isinstance(cited,list) else None
    if live and valid is True:
        from scripts.answer_guard import visible_citations
        try:
            visible=visible_citations(body.get("answer") or "")
            valid=set(visible)==set(cited) and len(allowed)==len(sources)
        except (ValueError,TypeError):
            valid=False
    expected=case.get("expected_status") if live else None
    from scripts.answer_evaluation import assess
    rubric=assess(body,case) if live and any(k in case for k in ("expected_facts","forbidden_facts","expected_pages")) else None
    return {**({"answer_rubric":rubric} if rubric is not None else {}),"mode":body.get("mode") if body.get("mode") in ("LIVE","MOCK","OFFLINE") else None,
            "answer_status":status if status in ("ANSWER","PARTIAL","ABSTAIN") else None,
            "expected_status":expected,"expected_match":status==expected if expected else None,
            "budget_status":((usage.get("answer_policy") or {}).get("chat_budget") or {}).get("status"),
            "verification_status":body.get("verification_status") if body.get("verification_status") in ("PASSED","REJECTED","NOT_APPLICABLE") else None,
            "answer_present":isinstance(body.get("answer"),str) and bool(body["answer"].strip()),
            "source_count":len(sources),"citation_count":len(cited) if isinstance(cited,list) else None,
            "citations_valid":valid,"truncated":usage.get("truncated") if type(usage.get("truncated")) is bool else (False if usage.get("llm_calls")==0 else None),
            "server_elapsed_ms":number(usage.get("elapsed_ms")),
            "timings_ms":{key:number((usage.get("timings_ms") or {}).get(key)) for key in
                          ("db_preflight","embedding","db_search","db_connection_release","evidence_selection","llm")},
            "embedding_calls":number(usage.get("embedding_calls")),"llm_calls":number(usage.get("llm_calls")),
            "input_tokens":number(usage.get("input_tokens")),"output_tokens":number(usage.get("output_tokens")),
            "reasoning_tokens":number(usage.get("reasoning_tokens")),
            "cached_input_tokens":number(usage.get("cached_input_tokens")),
            "planner_input_tokens":number(usage.get("planner_input_tokens")),
            "planner_output_tokens":number(usage.get("planner_output_tokens")),
            "answer_cache_hit":usage.get("answer_cache_hit") if type(usage.get("answer_cache_hit")) is bool else None,
            "message_utf8_bytes":number((usage.get("prompt_regions") or {}).get("message_utf8_bytes"))}

def strict_result(row):
    from scripts.eval_v10_live_compare import valid,tokens,numeric
    return valid(row) and tokens(row) is not None and row.get("answer_cache_hit") is False and all(numeric(row.get(k)) for k in ("server_elapsed_ms","client_elapsed_ms"))

def run(cases,live=False,repeat=1,port=8000,token=None,opener=None,*,stop_on_error=False):
    if not 1<=repeat<=3 or len(cases)*repeat>12 or not 1<=port<=65535:
        raise ValueError("invalid request budget or port")
    if live and not token:raise ValueError("local POC_TOKEN required")
    opener=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    results=[]
    planned=len(cases)*repeat
    def report():
        return {"scope":"local authorized API; no semantic correctness claim","live":live,"requests":len(results),"planned_requests":planned,"complete":len(results)==planned,"results":results}
    for i in range(repeat):
        for case in cases:
            item={"case":case["id"],"repeat":i+1,
                  "rubric_labeled":bool(live and case.get("expected_status") and any(k in case for k in ("expected_facts","forbidden_facts","expected_pages")))}
            if live:item["case_fingerprint"]=case_fingerprint(case,token)
            headers={"Content-Type":"application/json"}
            if live:headers["Authorization"]="Bearer "+token
            req=urllib.request.Request(f"http://127.0.0.1:{port}/api/query",
                data=json.dumps({"question":case["question"],"live":live},ensure_ascii=False).encode("utf-8"),
                headers=headers,method="POST")
            started=time.perf_counter()
            try:
                with opener.open(req,timeout=120) as response:
                    item["http"]=response.status
                    raw=response.read(1024*1024+1)
                    if len(raw)>1024*1024:raise ValueError("oversized response")
                    body=json.loads(raw)
                    item.update(summarize(body,case,live))
            except urllib.error.HTTPError as e:
                item["http"]=e.code
                item["error"]="HTTP_ERROR"
            except Exception:
                item["error"]="REQUEST_OR_RESPONSE_ERROR"
            item["client_elapsed_ms"]=round((time.perf_counter()-started)*1000,2)
            results.append(item)
            # Do not send remaining authorized requests after an unexpected response if selected.
            if stop_on_error and (item.get("http")!=200 or "error" in item or item.get("mode")!=("LIVE" if live else "MOCK") or item.get("expected_match") is False or item.get("citations_valid") is False or item.get("truncated") is True or not item.get("answer_present") or (item.get("answer_rubric") or {}).get("rubric_pass") is False or (live and item.get("rubric_labeled") and not strict_result(item))):
                return report()
    return report()

def efficiency(report):
    """Only score independently rubric-labeled LIVE cases. Missing usage is not zero."""
    rows=report["results"]
    if not report.get("live"):return {"scope":"MOCK: no answer accuracy or token efficiency"}
    eligible=[r for r in rows if r.get("rubric_labeled") is True or ("rubric_labeled" not in r and r.get("expected_status") and r.get("answer_rubric") is not None)]
    if not eligible:return {"scope":"no independently labeled fact/page rubric","labeled":0}
    def correct(r):return r.get("http")==200 and r.get("expected_match") is True and (r.get("answer_rubric") or {}).get("rubric_pass") is True and r.get("citations_valid") is not False and not r.get("truncated")
    count=sum(correct(r) for r in eligible)
    known=all(type(r.get("input_tokens")) in (int,float) and type(r.get("output_tokens")) in (int,float) for r in eligible)
    tokens=sum(r["input_tokens"]+r["output_tokens"]+(r.get("planner_input_tokens") or 0)+(r.get("planner_output_tokens") or 0) for r in eligible) if known else None
    elapsed=sum(r["client_elapsed_ms"] for r in eligible)
    return {"scope":"labeled rubric, not semantic correctness; final generation plus reported planner tokens, embedding excluded",
            "labeled":len(eligible),"correct":count,"accuracy":count/len(eligible),
            "tokens":tokens,"tokens_per_correct":tokens/count if tokens is not None and count else None,
            "ms_per_correct":elapsed/count if count else None,
            "mean_ms":elapsed/len(eligible)}

def compare(base,current):
    if base.get("live")!=current.get("live"):
        raise ValueError("cannot compare different modes")
    ids={r["case"] for r in current["results"]}
    if ids!={r["case"] for r in base["results"]}:raise ValueError("case set mismatch")
    result={}
    for cid in sorted(ids):
        def vals(report):
            return [r["client_elapsed_ms"] for r in report["results"] if r["case"]==cid and r.get("http")==200 and "error" not in r]
        old,new=vals(base),vals(current)
        result[cid]={"baseline_successes":len(old),"current_successes":len(new),
                     "baseline_mean_ms":round(mean(old),2) if old else None,
                     "current_mean_ms":round(mean(new),2) if new else None,
                     "delta_ms":round(mean(new)-mean(old),2) if old and new else None}
    result["efficiency"]={"baseline":efficiency(base),"current":efficiency(current)}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true",help="explicitly permit authorized paid requests")
    p.add_argument("--repeat",type=int,default=1)
    p.add_argument("--port",type=int,default=8000)
    p.add_argument("--case-file",type=Path)
    p.add_argument("--report",type=Path)
    p.add_argument("--compare",type=Path)
    p.add_argument("--stop-on-error",action="store_true",help="stop before subsequent requests on unexpected result")
    a=p.parse_args()
    if a.report and (a.report.suffix.lower()!=".json" or a.report.exists()):
        p.error("report must be a new .json path")
    try:
        cases=load_cases(a.case_file)
        token=(os.getenv("POC_TOKEN") or dotenv_values(".env").get("POC_TOKEN")) if a.live else None
        result=run(cases,a.live,a.repeat,a.port,token,stop_on_error=a.stop_on_error)
        if a.compare:result["comparison"]=compare(json.loads(a.compare.read_text(encoding="utf-8")),result)
        report=json.dumps(result,ensure_ascii=False,indent=2)
        if a.report:
            with a.report.open("x",encoding="utf-8") as stream:stream.write(report+"\n")
        print(report)
        return int(not result["complete"] or any(r.get("http")!=200 or "error" in r or r.get("expected_match") is False or r.get("citations_valid") is False or r.get("truncated") or not r.get("answer_present") or (r.get("answer_rubric") or {}).get("rubric_pass") is False for r in result["results"]))
    except Exception:
        print("BENCHMARK_INPUT_OR_REPORT_ERROR")
        return 2
if __name__=="__main__":raise SystemExit(main())
