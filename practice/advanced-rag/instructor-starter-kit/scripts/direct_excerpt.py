"""Narrow explicit original-text lookup, no generated or inferred answer."""
import os,re
from scripts.personal_lexical import exact_terms,count_term
from scripts.evidence import strip_notice
from rag_quality_v4.support import UNTRUSTED

REQUEST=re.compile(r"^\s*(?:[A-Za-z][A-Za-z0-9]*[-_]\d+[A-Za-z0-9_-]*|[A-Za-z]+\d+[A-Za-z0-9]*|제\s*\d+\s*조)\s*(?:관련\s*)?원문\s*(?:보여\s*줘|보여\s*주세요|발췌|확인)?[?？.]*\s*$")

def lookup(state):
    if os.getenv("RAG_DIRECT_EXCERPT")!="1" or os.getenv("RAG_ANSWER_CHAIN")!="lcel" or os.getenv("RAG_GROUNDING_MODE")!="extractive":return None
    q=state["question"]
    prior=state.get("usage") or {}
    if not state.get("live") or state.get("previous_question") or prior.get("llm_calls",0) or not REQUEST.fullmatch(q):return None
    terms=exact_terms(q)
    if len(terms)!=1:return None
    matches=[]
    for row in state.get("evidence",[]):
        text=strip_notice(row.get("content") or "",row.get("notice")).strip()
        if count_term(terms[0],text)>0:matches.append((row,text))
    if len(matches)!=1:return None
    row,text=matches[0]
    # The zero-generation route cannot add an uncited fictional-scope explanation.
    # Keep synthetic/training sources on the normal validated answer route.
    if row.get("material")=="synthetic" or row.get("notice"):return None
    # Never trim to a guessed answer span; a complete single-sentence chunk only.
    if not 1<=len(text)<=700 or UNTRUSTED.search(text) or not re.search(r"[.!?。]$",text):return None
    if len(re.split(r"(?<=[.!?。])\s+|\n+", text)) != 1:return None
    from scripts.compact_answer import decode,rendered_sentences
    from api.rag_lcel import validate_sources
    from scripts.answer_guard import check_quantities
    from scripts.grounding_policy import check_extractive
    try:
        index=next(i for i,r in enumerate(state["evidence"],1) if r is row)
        ans=decode({"decision":"PARTIAL","sentences":[{"text":text,"sources":[f"S{index}"]}]},state)
        validate_sources(ans,{str(r["id"]) for r in state["evidence"]})
        check_quantities(ans.answer,state["evidence"])
        check_extractive(ans.answer,state["evidence"])
    except ValueError:
        return None
    return {"answer":ans.answer,"answer_status":"PARTIAL","cited_source_ids":ans.citations,
            "verification_status":"PASSED","recovery_status":"DIRECT_EXCERPT",
            "answer_sentences":rendered_sentences(ans.answer),
            "usage":{**prior,"llm_calls":0,"input_tokens":0,"output_tokens":0,"reasoning_tokens":0,
                     "answer_cache_hit":False,"truncated":False,"empty_answer":False,
                     "answer_policy":{"direct_excerpt":True}}}
