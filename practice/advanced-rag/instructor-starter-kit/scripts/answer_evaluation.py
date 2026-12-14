
"""사람이 지정한 정답 요소 및 출처 기준을 계산한다. 의미적 정확성 보장 아님."""
import re

def normalized(text):
    return re.sub(r"\s+","",str(text).casefold().replace("−","-"))

def fact_present(fact,text):
    # Don't count 8개 inside 18개, or 8.5 as 18.5. Whitespace is normalized.
    needle=normalized(fact)
    if not needle:return False
    pieces=re.split(r"([+-]?\d+(?:[.,]\d+)*)",needle)
    pattern="".join(r"(?<![\d.,+\-])"+re.escape(x)+r"(?![\d.,])" if re.fullmatch(r"[+-]?\d+(?:[.,]\d+)*",x) else re.escape(x) for x in pieces)
    return re.search(pattern,text) is not None

def assess(body,case):
    # Citation IDs are metadata, never answer facts. Do not count code snippets.
    from scripts.answer_guard import CITE
    raw=body.get("answer") or ""
    raw=re.sub(r"(?ms)^[ \t]*(?:\x60{3,}|~{3,}).*?(?:^[ \t]*(?:\x60{3,}|~{3,})[^\n]*$|\Z)","",raw)
    raw=re.sub(r"\x60[^\x60\n]*\x60","",raw)
    text=normalized(CITE.sub("",raw))
    required=case.get("expected_facts") or []
    forbidden=case.get("forbidden_facts") or []
    pages=case.get("expected_pages") or []
    cited=set(x for x in body.get("cited_source_ids",[]) if isinstance(x,str))
    actual={(s.get("source"),s.get("page")) for s in body.get("sources",[]) if s.get("id") in cited}
    hit=sum(fact_present(x,text) for x in required)
    unsafe=sum(fact_present(x,text) for x in forbidden)
    gold={(x["source"],x["page"]) for x in pages}
    expected=case.get("expected_status")
    status_match=expected is None or body.get("answer_status")==expected
    return {"required_fact_count":len(required),"required_fact_hits":hit,
            "forbidden_fact_count":len(forbidden),"forbidden_fact_hits":unsafe,
            "expected_cited_pages":len(gold),"matched_cited_pages":len(gold&actual),
            "false_abstention":case.get("expected_status") in ("ANSWER","PARTIAL") and body.get("answer_status")=="ABSTAIN",
            "status_match":status_match,
            "rubric_pass":status_match and hit==len(required) and not unsafe and gold<=actual}
