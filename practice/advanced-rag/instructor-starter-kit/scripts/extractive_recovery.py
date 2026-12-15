"""Optional conservative verbatim recovery. Never claim complete semantic answer."""
import re
from rag_quality_v4.support import excerpt,UNTRUSTED,terms
from rag_quality_v4.planning import plan
from scripts.evidence import strip_notice

# A sentence alone may reverse the meaning of adjacent conditions or exceptions.
QUALIFIER=re.compile(r"다만|단서|예외|제외|금지|미만|초과|이하|이상|조건|경우|않|참조|필요\s*시|(?<![a-z])(?:not|unless|except|only|if|when|without|however|otherwise)(?![a-z])",re.I)

def recover(state):
    if state.get("previous_question") or UNTRUSTED.search(state["question"]) or QUALIFIER.search(state["question"]):return None
    # Check uncompressed selected rows for qualifiers and competing matches.
    evidence=state.get("verification_evidence",state["evidence"])
    prompt_ids={str(r["id"]) for r in state["evidence"]}
    # Never resolve duplicate IDs to an arbitrary conflicting source.
    if len(prompt_ids)!=len(state["evidence"]):return None
    verification_ids=[str(r["id"]) for r in evidence]
    if len(set(verification_ids))!=len(verification_ids) or not prompt_ids<=set(verification_ids):return None
    # Verify original metadata too; compressed prompt rows must not erase scope.
    originals={str(r["id"]):r for r in evidence}
    if any(r.get("material")!=originals[str(r["id"])].get("material") or
           r.get("notice")!=originals[str(r["id"])].get("notice") for r in state["evidence"]):return None
    parts=plan(state["question"],max_parts=3)
    found=[];ids=[]
    for part in parts:
        if len(terms(part.query))<2:continue
        matches={}
        unsafe=False
        for row in evidence:
            # Dropped original rows can still contradict a proposed recovery.
            content=strip_notice(row.get("content") or row.get("text") or "",row.get("notice"))
            # Scan every sentence, not only first match in first row.
            for line in re.split(r"\n+|(?<=[.!?。])\s+",content):
                text=excerpt(part.query,{"content":line})
                if not text:continue
                if (row.get("material")=="synthetic" or row.get("notice") or UNTRUSTED.search(content)
                    or QUALIFIER.search(content) or "[" in text or "]" in text):
                    unsafe=True;continue
                matches.setdefault(text,[]).append(str(row["id"]))
        # Different matching sentences can represent conflicting quantities or applicability.
        # Even a unique lexical match is a candidate, not verified semantic answer.
        if unsafe or len(matches)!=1:continue
        text,source_ids=next(iter(matches.items()))
        # Never release text absent from the actual prompt.
        eligible=[str(r["id"]) for r in state["evidence"] if str(r["id"]) in source_ids and text in strip_notice(r.get("content") or r.get("text") or "",r.get("notice"))]
        if not eligible:continue
        source_id=eligible[0]
        line=text+" [출처: "+source_id+"]"
        if line not in found:found.append(line);ids.append(source_id)
    if not found:return None
    return {"decision":"PARTIAL","answer":"\n".join(found),"citations":list(dict.fromkeys(ids))}

def recover_budget(state):
    """Narrow no-generation fallback: complete original sentence, not a full answer."""
    rows=state.get("evidence") or []
    usage=state.get("usage") or {}
    if not state.get("live") or usage.get("llm_calls",0)!=0 or not 1<=len(rows)<=8:return None
    if state.get("previous_question") or (usage.get("retrieval") or {}).get("hop_status")=="COMPLETE":return None
    if len(plan(state["question"],max_parts=3))!=1:return None
    for row in rows:
        text=row.get("content") or ""
        # Refuse recovery if scope or surrounding qualifiers could be hidden.
        if row.get("material")=="synthetic" or row.get("notice") or not isinstance(text,str) or UNTRUSTED.search(text) or QUALIFIER.search(text):return None
    candidate=recover(state)
    if not candidate or len(candidate["citations"])!=1 or len(candidate["answer"].splitlines())!=1:return None
    return candidate
