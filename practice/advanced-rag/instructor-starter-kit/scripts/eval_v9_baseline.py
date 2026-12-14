"""Remote validation against a recorded LIVE reference, without using private data or paid APIs."""
import hashlib
import json
import os
from statistics import mean
from time import perf_counter
from unittest.mock import patch
from agentic.retrieval import LocalHashEmbeddings,LocalSearchBackend
from api.index import build_messages
from api.rag_lcel import CONTRACT,RagAnswer,validate_sources
from scripts.answer_guard import check_quantities
from scripts.compact_answer import CompactAnswer,compact_messages,region_metrics,dump,decode
from scripts.answer_budget import prepare
from scripts.eval_v7_combinations import search,linked_cases
from scripts.eval_v5_retrieval import CASES,fixture_rows,metrics
from scripts.eval_v6_challenge import CASES as CHALLENGE,corpus
from scripts.multihop import aggregate,bridge_status,withhold_incomplete_link

BASELINE={"source":"book/lessons/advanced-rag/chapter02/validation.md","commit":"80c645a","scope":"one historical LIVE execution, factual answer not independently verified",
          "input_tokens":1970,"output_tokens":951,"reasoning_tokens_in_output":222,"total_chat_tokens":2921,
          "elapsed_ms":13029.62,"selected_chunks":3,"context_chars":1521,"max_output_tokens":2400,
          "llm_calls":1,"ranking":"vector","actual_question_available":False}
def sizes(state):
    old=build_messages(state)
    old=[(old[0][0],old[0][1]+CONTRACT),old[1]]
    new=compact_messages(state)
    a,b=region_metrics(old,RagAnswer),region_metrics(new,CompactAnswer)
    total=lambda x:x["message_utf8_bytes"]+x["schema_utf8_bytes"]
    return {"before_bytes":total(a),"after_bytes":total(b),"reduction":1-total(b)/total(a)}

def shape_fixture():
    # Match historical context length and count only. Content is fictional, not a replay of private evidence.
    statements=["청색 기록표 확인 요일은 수요일이다.","청색 기록표 보관 위치는 동쪽 서랍이다.","청색 기록표 확인 담당은 교육 관리자이다."]
    filler="별도의 가상 기록은 교육용 예시로 사용한다. "
    rows=[]
    for i,s in enumerate(statements,1):
        text=s+" "+filler*30
        text=text[:507]
        rows.append({"id":hashlib.sha256(b"shape-only").hexdigest()+f":{i}:0","source":"fixture.pdf","page":i,"content":text,
                     "similarity":.8,"query_index":0,"rank":i})
    if not (sum(len(r["content"]) for r in rows)==1521):raise AssertionError("scripts/eval_v9_baseline.py:41 check failed")
    state={"live":True,"route":"prevention","question":"청색 기록표의 확인 요일과 보관 위치와 담당은?","evidence":rows}
    reference={"decision":"ANSWER","sentences":[{"text":s,"sources":[f"S{i}"]} for i,s in enumerate(statements,1)]}
    return state,reference

def shape():
    state,reference=shape_fixture()
    rows=state["evidence"]
    decoded=decode(reference,state)
    validate_sources(decoded,{r["id"] for r in rows});check_quantities(decoded.answer,rows)
    from scripts.lean_answer import LeanAnswer,messages as lean_messages,decode_lean
    lean_ref={"d":"A","s":[{"t":x["text"],"r":x["sources"]} for x in reference["sentences"]]}
    lean_decoded=decode_lean(lean_ref,state)
    if not (lean_decoded==decoded):raise AssertionError("scripts/eval_v9_baseline.py:54 check failed")
    lean=region_metrics(lean_messages(state),LeanAnswer)
    return {**sizes(state),"lean_input_bytes":lean["message_utf8_bytes"]+lean["schema_utf8_bytes"],
            "lean_output_bytes":len(dump(lean_ref).encode()),"lean_citation_roundtrip":True,
            "selected_chunks":3,"context_chars":1521,
            "output_before_bytes":len(dump(decoded.model_dump()).encode()),"output_after_bytes":len(dump(reference).encode()),
            "citation_roundtrip":True,"scope":"synthetic size-matched input only, not same factual content or real provider token count"}

def evaluate_set(rows,cases):
    emb=LocalHashEmbeddings();backend=LocalSearchBackend(rows,emb)
    policies=[("vector",False,False),("full_hybrid",False,False),("adaptive_strict",False,False),
              ("adaptive_strict",True,False),("adaptive_strict",True,True),("linked_hop",True,True)]
    result={}
    for name,adaptive,extract in policies:
        key=name+("_v9_budget" if adaptive else "")+("_window" if extract else "")
        items=[]
        for cid,q,gold in cases:
            start=perf_counter()
            got=search(backend,emb,q,name,question_policy=adaptive)
            if name=="linked_hop":
                status,link=bridge_status(q,got["evidence"])
                if link:got=aggregate(got,search(backend,emb,link["query"],name,True,question_policy=adaptive),link)
                elif status!="NOT_REQUESTED":got=withhold_incomplete_link(got,status)
            s={"question":q,"route":"prevention","live":True,**got}
            before=sum(len(r["content"]) for r in s["evidence"])
            with patch.dict(os.environ,{"RAG_COMPACT_ANSWER":"1","RAG_ADAPTIVE_ANSWER":str(int(adaptive)),"RAG_SENTENCE_EVIDENCE":str(int(extract))}):
                s,_,_=prepare(s,2400)
            ev=s["evidence"]
            m=metrics([(r["source"],r["page"]) for r in ev],gold,k=8)
            items.append({"case":cid,"recall":m["recall"],"negative":not gold,"returned":bool(ev),
                          "selected":len(ev),"context_before":before,"context_after":sum(len(r["content"]) for r in ev),
                          "local_ms":round((perf_counter()-start)*1000,3)})
        pos=[i for i in items if not i["negative"]];neg=[i for i in items if i["negative"]]
        result[key]={"cases":len(items),"recall":mean(i["recall"] for i in pos) if pos else None,
                     "negative_return_rate":mean(i["returned"] for i in neg) if neg else None,
                     "mean_context_before":mean(i["context_before"] for i in items),
                     "mean_context_after":mean(i["context_after"] for i in items),
                     "mean_selected":mean(i["selected"] for i in items),"mean_local_ms":mean(i["local_ms"] for i in items),"items":items}
    return result

def evaluate():
    with patch.dict(os.environ,{"RAG_DB_BACKEND":"postgres","RAG_DATA_MODE":"legacy","RAG_LOCAL_TOKENIZER_JSON":""}):
        links,cases=linked_cases()
        sets={"development":evaluate_set(fixture_rows(),CASES),"challenge":evaluate_set(corpus(),CHALLENGE),"linked":evaluate_set(links,cases)}
        return {"historical_live_reference":BASELINE,"actual_live_comparison":{"status":"NOT_RUN","token_delta":None,"latency_delta_ms":None},
                "shape_matched":shape(),"sets":sets,"scope":"remote synthetic retrieval/serialization only",
                "external_calls":0,"promotion_allowed":False}
if __name__=="__main__":print(json.dumps(evaluate(),ensure_ascii=False,indent=2))
