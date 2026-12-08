"""Development fixture decision benchmark. No network. Not a held-out or answer-correctness evaluation."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from .runtime import fixture_rows,query

# Development scenarios deliberately use fixture topics, never imported by runtime.
CASES=[
    ("single","사다리 각도는 몇 도인가요?","ANSWER"),
    ("partial","사다리 각도는 몇 도인가요? 서울 날씨는 무엇인가요?","PARTIAL"),
    ("unrelated","오늘 서울 날씨는?","ABSTAIN"),
    ("related_missing","사다리 실제 보유 수량은 몇 개인가요?","ABSTAIN"),
    ("compare_missing","고소 작업과 밀폐 공간 작업의 위험요인을 비교해 줘.","ABSTAIN"),
]

def evaluate():
    rows=fixture_rows()
    out={"scope":"synthetic development fixtures; decision only","external_calls":0}
    for strategy in ("baseline","hybrid"):
        results=[]
        for cid,q,gold in CASES:
            r=query(q,rows,strategy=strategy)
            used=r["usage"]
            out["external_calls"]+=sum(used[k] for k in ("embedding_calls","llm_calls","db_calls"))
            results.append({"case":cid,"question":q,"expected":gold,"actual":r["decision"],"passed":gold==r["decision"],
                            "search_calls":used["search_calls"],"context_chars":used["context_chars"],"elapsed_ms":used["elapsed_ms"]})
        out[strategy]={"passed":all(r["passed"] for r in results),"cases":results,"correct":sum(r["passed"] for r in results),"total":len(results)}
    return out

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path)
    a=p.parse_args(argv)
    if a.report and (a.report.suffix.lower()!=".json" or a.report.exists()):
        p.error("report must be a new JSON file")
    out=evaluate()
    text=json.dumps(out,ensure_ascii=False,indent=2)
    if a.report:
        with a.report.open("x",encoding="utf-8") as f:
            f.write(text+"\n")
    print(text)
    return int(not out["hybrid"]["passed"] or out["external_calls"]!=0)
if __name__=="__main__":
    raise SystemExit(main())
