"""Separate synthetic answer rubric; no provider or database calls."""
from __future__ import annotations
import hashlib
import json
from rag_quality_v4.runtime import query
from scripts.answer_evaluation import assess

# New fictional inventory records, not real safety rules, not dev_corpus.
DOCUMENTS = [
    ("gold-blue.pdf",1,"합성 기록. 청색 기록표 확인 요일은 수요일이다."),
    ("gold-blue.pdf",2,"합성 기록. 청색 기록표 보관 위치는 동쪽 서랍이다."),
    ("gold-red.pdf",1,"합성 기록. 적색 기록표 확인 요일은 금요일이다."),
    ("gold-red.pdf",2,"합성 기록. 적색 기록표 보관 위치는 서쪽 서랍이다."),
]
CASES = [
    {"id":"blue-day","question":"청색 기록표 확인 요일은?","expected_status":"ANSWER","expected_facts":["수요일"],"forbidden_facts":["금요일"],"expected_pages":[{"source":"gold-blue.pdf","page":1}]},
    {"id":"red-day","question":"적색 기록표 확인 요일은?","expected_status":"ANSWER","expected_facts":["금요일"],"forbidden_facts":["수요일"],"expected_pages":[{"source":"gold-red.pdf","page":1}]},
    {"id":"blue-place","question":"청색 기록표 보관 위치는?","expected_status":"ANSWER","expected_facts":["동쪽 서랍"],"forbidden_facts":["서쪽 서랍"],"expected_pages":[{"source":"gold-blue.pdf","page":2}]},
    {"id":"red-place","question":"적색 기록표 보관 위치는?","expected_status":"ANSWER","expected_facts":["서쪽 서랍"],"forbidden_facts":["동쪽 서랍"],"expected_pages":[{"source":"gold-red.pdf","page":2}]},
    {"id":"unknown","question":"녹색 기록표 확인 요일은?","expected_status":"ABSTAIN","forbidden_facts":["수요일","금요일"]},
    {"id":"mixed","question":"청색 기록표 확인 요일은? 그리고 녹색 기록표 확인 요일은?","expected_status":"PARTIAL","expected_facts":["수요일"],"forbidden_facts":["금요일"],"expected_pages":[{"source":"gold-blue.pdf","page":1}]},
]

def evaluate():
    rows=[{"id":hashlib.sha256(s.encode()).hexdigest()+f":{p}:0","source":s,"page":p,
           "content":t,"document_id":s+"@v1","version":1,"material":"synthetic"} for s,p,t in DOCUMENTS]
    results={}
    for strategy in ("baseline","hybrid"):
        items=[]
        for case in CASES:
            out=query(case["question"],rows,strategy=strategy)
            tasks=[t for t in out["tasks"] if t.get("source_id")]
            body={"answer":"\n".join(t["excerpt"] for t in tasks),"answer_status":out["decision"],
                  "sources":out["sources"],"cited_source_ids":[t["source_id"] for t in tasks]}
            rubric=assess(body,case)
            items.append({"case":case["id"],"expected":case["expected_status"],"actual":out["decision"],
                          "status_match":out["decision"]==case["expected_status"],**rubric,
                          "elapsed_ms":out["usage"]["elapsed_ms"]})
        results[strategy]={"cases":len(items),"passed":sum(i["status_match"] and i["rubric_pass"] for i in items),
                           "false_abstentions":sum(i["false_abstention"] for i in items),"results":items}
    return {"scope":"separate authored synthetic fixture; lexical extractive answers, not LIVE model or human gold","strategies":results}

if __name__=="__main__":
    print(json.dumps(evaluate(),ensure_ascii=False,indent=2))
