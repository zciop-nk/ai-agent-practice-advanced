"""Execute the instructor's pinned Chapter 02/03 source. No paid calls or private DB."""
import argparse, json, os, subprocess, sys, time, urllib.request
from pathlib import Path
from statistics import median
from importlib.metadata import version

parser=argparse.ArgumentParser()
parser.add_argument("source",type=Path)
parser.add_argument("output",type=Path)
parser.add_argument("--suite",choices=["chapter02","chapter03"],required=True)
args=parser.parse_args()
root=args.source.resolve()
out=args.output.resolve()
out.mkdir(parents=True,exist_ok=True)
kit=root/"practice/advanced-rag/instructor-starter-kit"
lesson=root/"book/lessons/advanced-rag/chapter03"
example=root/"completed-examples/advanced-rag/chapter03"
env={**os.environ,"PYTHONIOENCODING":"utf-8","PYTHON_DOTENV_DISABLED":"1","LIVE_ENABLED":"0","LANGSMITH_TRACING":"false","LANGCHAIN_TRACING_V2":"false","OPENAI_API_KEY":"","LANGSMITH_API_KEY":"","LANGCHAIN_API_KEY":"","POC_TOKEN":"","DB_HOST":"","DB_PASSWORD":"","SUPABASE_URL":"","SUPABASE_SERVICE_ROLE_KEY":""}
# Never pass an approval flag to a model script.
steps=[]
def command(id,cwd,parts,*,expect=0,check=None,timeout=180,parse=False):
    assert "--approved" not in parts
    start=time.perf_counter()
    try:
        p=subprocess.run([sys.executable,*parts],cwd=cwd,env=env,encoding="utf-8",errors="replace",capture_output=True,timeout=timeout)
        (out/(id+".stdout.txt")).write_text(p.stdout,encoding="utf-8")
        (out/(id+".stderr.txt")).write_text(p.stderr,encoding="utf-8")
        result=json.loads(p.stdout) if parse and p.returncode==expect else None
        ok=p.returncode==expect and (check(result if parse else p.stdout+p.stderr) if check else True)
        row={"id":id,"status":"PASS" if ok else "FAIL","exit":p.returncode,"elapsed_ms":round((time.perf_counter()-start)*1000,2),"command":parts}
        if parse:row["result"]=result
    except Exception as e:
        row={"id":id,"status":"FAIL","error":type(e).__name__,"detail":str(e)[:240],"command":parts}
    steps.append(row)
    print(id,row["status"],flush=True)
    return row
def hold(id,reason):
    steps.append({"id":id,"status":"HOLD","reason":reason})
def l(id,*parts,**kw):
    return command(id,lesson,["lesson18_lab.py",*parts],parse=True,**kw)
def c(id,*parts,**kw):
    return command(id,example,["-m","ch03_example",*parts],parse=True,**kw)
def b(id,*parts,**kw):
    return command(id,kit,list(parts),**kw)
def mock_api():
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    with (out/"B3-server.txt").open("w",encoding="utf-8") as log:
        proc=subprocess.Popen([sys.executable,"-m","uvicorn","api.index:app","--host","127.0.0.1","--port",str(port)],cwd=kit,env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            base=f"http://127.0.0.1:{port}"
            for i in range(60):
                try:
                    with opener.open(base+"/api/health",timeout=2) as response:health=json.load(response)
                    break
                except OSError:
                    if proc.poll() is not None:raise RuntimeError("server exited")
                    time.sleep(.25)
            else:raise RuntimeError("health timeout")
            request=urllib.request.Request(base+"/api/query",data=json.dumps({"question":"안전대","live":False},ensure_ascii=False).encode(),headers={"Content-Type":"application/json"},method="POST")
            with opener.open(request,timeout=10) as response:body=json.load(response)
            assert health=={"status":"ok","mode":"instructor-poc"} and body["mode"]=="MOCK"
            assert body["usage"]["embedding_calls"]==body["usage"]["llm_calls"]==0
            assert body["sources"]==[]
            steps.append({"id":"B3","status":"PASS","health":health,"response":body})
        except Exception as e:
            steps.append({"id":"B3","status":"FAIL","error":type(e).__name__,"detail":str(e)[:200]})
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
def historical():
    folder=kit/"benchmarks/results"
    names=["live_benchmark_v3_result_20261211_115337_543753.json","live_stream_result_20261211_115154_655590.json","live_tool_e2e_result_20261211_120708_075466.json"]
    report={}
    for name in names:
        obj=json.loads((folder/name).read_text(encoding="utf-8"))
        # Record sanitized instructor data as-is, never attribute to student's fresh execution.
        report[name]=obj
    (out/"instructor-records.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    steps.append({"id":"CH02-records","status":"PASS","scope":"read existing instructor results, not fresh model execution","files":names})
commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
assert commit=="2a510e7d6069827f2672a0abab428795366592e2"
command("S01-pip-check",root,["-m","pip","check"])
if args.suite=="chapter02":
    for id,parts in [
        ("factual",["benchmarks/test_factual_check.py"]),
        ("async",["benchmarks/live_benchmark.py","--test-async"]),
        ("tool-definition",["benchmarks/live_tool_calling.py"]),
        ("tool-message",["benchmarks/tool_message_test.py"]),
        ("tool-security",["benchmarks/tool_security_test.py"]),
        ("benchmark-tests",["-m","pytest","-q","tests/test_benchmarks_offline.py"]),
    ]:b("CH02-"+id,*parts)
    b("CH02-revalidate","benchmarks/revalidate_live_results.py","--report","benchmarks/results/live_benchmark_result_20261211_113050_287067.json","--out",str(out/"revalidated.json"))
    historical()
    hold("CH02-LIVE","PM approval reported; no personal approved API credentials in CI, no fresh usage/cost.")
else:
    l("S02-load","load",check=lambda x:len(x)==3)
    command("S02-types",lesson,["-c","from lesson18_lab import documents; d=documents()[0]; print(type(d.page_content).__name__,type(dict(text=d.page_content)).__name__,type(d).__name__); print(d.metadata); assert type(d).__name__=='Document'"],check=lambda x:"str dict Document" in x)
    c("S03-corpus","corpus",check=lambda x:len(x)==6)
    c("S03-pages","documents","--document","SYN3-HARNESS",check=lambda x:len(x)==3 and [d["metadata"]["page"] for d in x]==[1,2,3])
    c("S03-injection","documents","--document","SYN3-INJECT",check=lambda x:len(x)==1)
    l("S04","metadata",check=lambda x:len(x)==3 and all({"document_id","source","page","version"}<=d.keys() for d in x))
    hold("B1","official approved KOSHA source PDF not supplied; attached lecture handouts are not that source")
    l("S05","split","--size","20","--overlap","5",check=lambda x:len(x)==3 and all("chunk_id" in d and "start_index" in d for d in x))
    l("S06-small","split","--size","12","--overlap","3",check=lambda x:len(x)==4)
    l("S06-large","split","--size","40","--overlap","8",check=lambda x:len(x)==3)
    command("S06-invalid",lesson,["lesson18_lab.py","split","--size","5","--overlap","5"],expect=1,check=lambda x:"require 0 <= overlap < size" in x)
    c("S07-default","split-compare",check=lambda x:len(x)==6)
    c("S07-small","split-compare","--size","140","--overlap","20",check=lambda x:len(x)==6)
    c("S08","config-compare",check=lambda x:len(x)==6)
    c("S09-default","chunk-ids",check=lambda x:x["same_text_version2_ids_differ"] and len(x["chunks"])==6)
    c("S09-small","chunk-ids","--size","140","--overlap","20",check=lambda x:x["same_text_version2_ids_differ"])
    hold("B2","requires approved official PDF and parser selected in B1")
    l("S10","embed","--question","안전대 실제 수량",check=lambda x:x["dimension"]==8 and len(x["query"])==8)
    l("S11-store","store",check=lambda x:x["stored"]==3 and x["persistence"]=="memory_only")
    l("S11-search","search","--question","안전대 실제 수량","--k","3",check=lambda x:len(x)==2 and x[0]["document_id"]=="FALL-01")
    l("S11-negative","search","--question","날씨","--k","3",check=lambda x:x==[])
    c("S12","index",check=lambda x:x["searchable_chunks"]==13 and x["embedding_document_calls_total"]==6 and len(x["second_run"])==6)
    c("S13","version",check=lambda x:x["search_doc_ids"]==["SYN3-RAILING@v2"])
    c("S14","retrieve",check=lambda x:x["type"]=="Document" and len(x["documents"])==4 and x["retriever"]["invoked"])
    command("S14-count",example,["-c","from ch03_example.pipeline import make_retriever; from ch03_example.store import build_index; index,_=build_index(); emb=index.embeddings; print(emb.document_calls,emb.query_calls); before=(emb.document_calls,emb.query_calls); d=make_retriever(index).invoke('안전대 착용 상태 점검은 어떻게 하나요?'); print(emb.document_calls,emb.query_calls,len(d)); assert (emb.document_calls,emb.query_calls)==(before[0],before[1]+1)"])
    l("S15","retrieve","--question","안전대 필요 수량",check=lambda x:len(x)==3 and x[0]["document_id"]=="FALL-02")
    c("S16-default","context")
    c("S16-dedupe","context","--question","죔줄 마모 점검과 교체 기준은?")
    c("S16-budget","context","--question","비계 조립 해체 작업 절차는?")
    l("S17-prompt","prompt","--question","안전대 실제 수량",check=lambda x:[m["role"] for m in x]==["system","human"])
    c("S17-answer","ask",check=lambda x:not x["abstained"] and x["validation"]["schema"]=="PASS" and x["validation"]["source_ids"]=="PASS" and x["validation"]["semantic_grounding"]=="NOT_VERIFIED")
    c("S18-source","ask","--model","unknown-source",check=lambda x:x["abstained"] and x["validation"]["reason"]=="UNKNOWN_SOURCE")
    c("S18-output","ask","--model","truncated",check=lambda x:x["abstained"] and x["validation"]["reason"]=="OUTPUT_INVALID")
    c("S19-budget","ask","--question","비계 조립 해체 작업 절차는?","--policy","budget",check=lambda x:x["abstained"] and x["model_calls"]==0 and x["validation"]["reason"]=="NO_EVIDENCE")
    c("S19-negative","ask","--question","내일 서울 날씨는 맑나요?",check=lambda x:x["abstained"])
    l("S19-no-hit","ask","--question","날씨",check=lambda x:x["abstained"] and x["model_api_calls"]==0)
    l("S19-ambiguous","ask","--question","안전대 수량",check=lambda x:x["abstained"])
    l("S19-partial","ask","--question","안전대 실제 수량과 관리 절차","--k","1",check=lambda x:x["abstained"])
    c("S20-scenarios","scenarios",check=lambda x:len(x)==7)
    l("S20-evaluate","evaluate",check=lambda x:len(x["results"])==5 and all(y["answer_correct"] and y["evidence_ids_correct"] and y["abstention_correct"] for y in x["results"]))
    command("S21-lesson",lesson,["-m","unittest","-v","test_lesson18_lab"],check=lambda x:"Ran 15 tests" in x)
    command("S21-example",example,["-m","unittest","discover","-v","-s","tests","-t","."],check=lambda x:"Ran 31 tests" in x)
    command("S21-kit",kit,["-m","pytest","-q","-rs"],timeout=300)
    mock_api()
    hold("B4","personal read-only DB access not configured or used in CI")
    hold("B5","personal authenticated Preview not accessible in CI")
    l("B6","manifest",check=lambda x:x=={"unchanged":["A"],"new":["C"],"changed":["B"],"removed":["D"]})
    hold("T1-T3","instructor demonstration only; no new PDF index or LIVE calls")
report={"suite":args.suite,"instructor_sha":commit,"python":sys.version,"packages":{name:version(name) for name in ["langchain-core","langchain-text-splitters","pypdf","pypdfium2","numpy","pydantic"]},"model_api_calls":0,"external_embedding_calls":0,"db_writes":0,"steps":steps}
(out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("SUMMARY",json.dumps({k:sum(s["status"]==k for s in steps) for k in ("PASS","FAIL","HOLD")}))
raise SystemExit(1 if any(s["status"]=="FAIL" for s in steps) else 0)
