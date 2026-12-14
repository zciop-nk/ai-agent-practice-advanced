"""Optional conservative verbatim recovery. Never claim complete semantic answer."""
import re
from rag_quality_v4.support import excerpt,UNTRUSTED,terms
from rag_quality_v4.planning import plan
from scripts.evidence import strip_notice

# A sentence alone may reverse the meaning of adjacent conditions or exceptions.
QUALIFIER=re.compile(r"다만|단서|예외|제외|금지|미만|초과|이하|이상|조건|경우|않|참조|필요\s*시|(?<![a-z])(?:not|unless|except|only|if|when|without|however|otherwise)(?![a-z])",re.I)

def recover(state):
    if state.get("previous_question") or UNTRUSTED.search(state["question"]) or QUALIFIER.search(state["question"]):return None
    parts=plan(state["question"],max_parts=3)
    found=[];ids=[]
    for part in parts:
        if len(terms(part.query))<2:continue
        matches={}
        unsafe=False
        for row in state["evidence"]:
            content=strip_notice(row.get("content") or row.get("text") or "",row.get("notice"))
            # Scan every sentence, not only first match in first row.
            for line in re.split(r"\n+|(?<=[.!?。])\s+",content):
                text=excerpt(part.query,{"content":line})
                if not text:continue
                if UNTRUSTED.search(content) or QUALIFIER.search(content) or "[" in text or "]" in text:
                    unsafe=True;continue
                matches.setdefault(text,[]).append(str(row["id"]))
        # Different matching sentences can represent conflicting quantities or applicability.
        # Even a unique lexical match is a candidate, not verified semantic answer.
        if unsafe or len(matches)!=1:continue
        text,source_ids=next(iter(matches.items()))
        source_id=source_ids[0]
        line=text+" [출처: "+source_id+"]"
        if line not in found:found.append(line);ids.append(source_id)
    if not found:return None
    return {"decision":"PARTIAL","answer":"\n".join(found),"citations":list(dict.fromkeys(ids))}
