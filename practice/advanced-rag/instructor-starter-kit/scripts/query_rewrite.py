"""Bounded deterministic search query variants. Never invent facts or use answer history."""
import re
from rag_quality_v4.planning import plan
from scripts.personal_lexical import exact_terms

def rewrite(question):
    # Only formatting and explicitly polite trailing phrases; preserve constraints.
    q=re.sub(r"\s+"," ",question).strip()
    q=re.sub(r"^(?:질문입니다[.:]\s*|혹시\s+)","",q)
    q=re.sub(r"\s*(?:알려\s*주세요|알려\s*줘|설명해\s*주세요|설명해\s*줘|부탁드립니다)[.?!？]*$","",q).strip()
    q=re.sub(r"제\s*(\d+)\s*조",r"제\1조",q)
    return q if q and set(exact_terms(q))==set(exact_terms(question)) else question

def build_queries(question, enabled=False):
    parts=plan(question,max_parts=2)
    if len(parts)>1:
        return [question]+[rewrite(p.query) if enabled else p.query for p in parts],True
    if enabled:
        alt=rewrite(question)
        if alt!=question and len(alt)>=4:
            return [question,alt],False
    return [question],False
