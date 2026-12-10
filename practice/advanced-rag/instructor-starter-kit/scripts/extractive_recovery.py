"""보류된 응답의 선택형 원문 발췌 복구. 추가 모델 호출 없음."""
from rag_quality_v4.support import excerpt,UNTRUSTED
from rag_quality_v4.planning import plan
from scripts.evidence import strip_notice

def recover(state):
    # Never claim a complete generated answer from lexical matching alone.
    parts=plan(state["question"],max_parts=2)
    found=[];ids=[]
    for part in parts:
        for row in state["evidence"]:
            content=strip_notice(row.get("content") or row.get("text") or "",row.get("notice"))
            text=excerpt(part.query,{"content":content})
            if not text or UNTRUSTED.search(text) or "[" in text or "]" in text:
                continue
            found.append(text+" [출처: "+str(row["id"])+"]")
            ids.append(str(row["id"]))
            break
    if not found:return None
    return {"decision":"PARTIAL","answer":"\n".join(found),"citations":list(dict.fromkeys(ids))}
