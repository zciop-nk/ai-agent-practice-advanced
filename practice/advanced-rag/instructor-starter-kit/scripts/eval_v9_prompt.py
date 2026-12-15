
"""Serialization comparison on identical synthetic evidence; no external calls or accuracy claim."""
import json
from scripts.compact_answer import CompactAnswer,compact_messages,region_metrics,decode,dump
from api.rag_lcel import RagAnswer,CONTRACT,validate_sources
from api.index import build_messages
from scripts.answer_guard import check_quantities
from scripts.eval_v7_answers import DOCUMENTS
import hashlib

def evaluate():
    rows=[{"id":hashlib.sha256(s.encode()).hexdigest()+f":{p}:0","source":s,"page":p,"content":t,
           "material":"synthetic","similarity":.8,"query_index":0,"rank":i+1,"version":1,"document_id":s+"@1"}
          for i,(s,p,t) in enumerate(DOCUMENTS)]
    state={"question":"청색 기록표 확인 요일과 보관 위치는?","route":"prevention","evidence":rows,"live":True}
    msgs=build_messages(state)
    old=[(msgs[0][0],msgs[0][1]+CONTRACT),msgs[1]]
    new=compact_messages(state)
    reference={"decision":"ANSWER","sentences":[{"text":"청색 기록표 확인 요일은 수요일이다.","sources":["S1"]},{"text":"청색 기록표 보관 위치는 동쪽 서랍이다.","sources":["S2"]}]}
    mapped=decode(reference,state)
    validate_sources(mapped,{r["id"] for r in rows})
    check_quantities(mapped.answer,rows)
    if not (mapped.citations==[rows[0]["id"],rows[1]["id"]]):raise AssertionError("scripts/eval_v9_prompt.py:23 check failed")
    baseline=region_metrics(old,RagAnswer);compact=region_metrics(new,CompactAnswer)
    def total(x):return x["message_utf8_bytes"]+x["schema_utf8_bytes"]
    a,b=total(baseline),total(compact)
    return {"scope":"synthetic serialization only; identical predetermined facts; not actual provider tokens or generation accuracy",
            "baseline":baseline,"compact":compact,"serialized_input_bytes_before":a,"serialized_input_bytes_after":b,
            "serialized_input_reduction":(a-b)/a,
            "serialized_output_bytes_before":len(dump(mapped.model_dump()).encode()),
            "serialized_output_bytes_after":len(dump(reference).encode()),"citation_roundtrip":True,"external_calls":0}

if __name__=="__main__":print(json.dumps(evaluate(),ensure_ascii=False,indent=2))
