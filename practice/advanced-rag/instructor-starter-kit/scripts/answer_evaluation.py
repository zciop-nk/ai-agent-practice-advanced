
"""사람이 지정한 정답 요소 및 출처 기준을 계산한다. 의미적 정확성 보장 아님."""
import re

def normalized(text):
    return re.sub(r"\s+","",str(text).casefold())

def assess(body,case):
    text=normalized(body.get("answer") or "")
    required=case.get("expected_facts") or []
    forbidden=case.get("forbidden_facts") or []
    pages=case.get("expected_pages") or []
    cited=set(x for x in body.get("cited_source_ids",[]) if isinstance(x,str))
    actual={(s.get("source"),s.get("page")) for s in body.get("sources",[]) if s.get("id") in cited}
    hit=sum(normalized(x) in text for x in required)
    unsafe=sum(normalized(x) in text for x in forbidden)
    gold={(x["source"],x["page"]) for x in pages}
    return {"required_fact_count":len(required),"required_fact_hits":hit,
            "forbidden_fact_count":len(forbidden),"forbidden_fact_hits":unsafe,
            "expected_cited_pages":len(gold),"matched_cited_pages":len(gold&actual),
            "false_abstention":case.get("expected_status") in ("ANSWER","PARTIAL") and body.get("answer_status")=="ABSTAIN",
            "rubric_pass":hit==len(required) and not unsafe and gold<=actual}
