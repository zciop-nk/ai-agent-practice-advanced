"""Opt-in bounded question policies; heuristics, not calibrated difficulty."""
import os
import re
from scripts.personal_lexical import exact_terms,personal_terms,count_term
from scripts.query_rewrite import build_queries
from scripts.evidence import strip_notice

def classify(question):
    _,composite=build_queries(question)
    if composite or re.search(r"비교|차이|원인.*대책|종합|단계별|참조|연관|관련.*규정",question):
        return "complex"
    if exact_terms(question) or re.search(r"몇\s*(?:개|명|미터|회|시간)|얼마|수량|조항",question):
        return "exact"
    return "simple"

def policy(question,cap):
    if not 1<=cap<=4000:raise ValueError("invalid max tokens")
    kind=classify(question)
    k,chars,sentences,tokens,effort={"exact":(3,3500,4,1200,"low"),
        "simple":(4,6500,6,1600,"low"),"complex":(6,12000,12,2800,"medium")}[kind]
    return {"kind":kind,"final_k":k,"context_chars":chars,"sentence_limit":sentences,
            "max_output_tokens":min(tokens,cap),"reasoning_effort":effort}

def extract_window(question,row):
    """Keep original contiguous whole lines/sentences plus neighbors; never splice or paraphrase.
    Tables and legal/range/list structures are kept whole; ambiguous matches keep all text."""
    text=strip_notice(row["content"],row.get("notice"))
    from scripts.budget_windows import PROTECTED
    if PROTECTED.search(text) or PROTECTED.search(question):return text
    if len(text)<450 or re.search(r"\||(?:^|\n)\s*(?:[-*•]|\d+[.)])\s|제\s*\d+\s*조|이하|이상|미만|초과|다만|단서|예외|금지|제외|않[는다]|아니[다라]|경우에만|조건부|~|≤|≥",text):
        return text
    if classify(question)=="complex":return text
    terms=personal_terms(question)
    if len(terms)<2:return text
    matches=list(re.finditer(r".+?(?:[.!?。](?=\s|$)|\n+|$)",text,re.S))
    if len(matches)<4 or "".join(x.group() for x in matches)!=text:return text
    hits=[i for i,m in enumerate(matches) if sum(count_term(t,m.group())>0 for t in terms)>=min(2,len(terms))]
    if not hits:return text
    lo,hi=max(0,min(hits)-1),min(len(matches)-1,max(hits)+1)
    window=text[matches[lo].start():matches[hi].end()]
    return window if len(window)<len(text) else text

def prepare(state,cap):
    q=state.get("search_question") or state["question"]
    active=os.getenv("RAG_ADAPTIVE_ANSWER")=="1"
    extract=os.getenv("RAG_SENTENCE_EVIDENCE")=="1"
    if not active and not extract:return state,cap,{}
    if os.getenv("RAG_COMPACT_ANSWER")!="1":
        raise ValueError("adaptive answer policy requires compact LCEL")
    p=policy(q,cap) if active else {"kind":classify(q),"final_k":8,"context_chars":24000,"sentence_limit":24,
                                     "max_output_tokens":cap,"reasoning_effort":"low"}
    originals=state.get("evidence") or []
    # Keep all selected bridge sources for complex/link queries, fail closed if budget is exceeded.
    linked=(state.get("usage",{}).get("retrieval",{}).get("hop_status")=="COMPLETE")
    chosen=[];used=0
    from scripts.budget_windows import PROTECTED
    for row in originals:
        text=extract_window(q,row) if extract and not linked else strip_notice(row["content"],row.get("notice"))
        if not text.strip():continue
        if used+len(text)>p["context_chars"]:
            if linked or PROTECTED.search(text):
                return {**state,"evidence":[],"answer_policy":p},p["max_output_tokens"],{"kind":p["kind"],"context_limit":True,"protected_context_held":True}
            continue
        chosen.append({**row,"content":text});used+=len(text)
    # Composite subquestion coverage must not silently disappear under a context cap.
    parts={r.get("query_index") for r in originals if type(r.get("query_index")) is int and r["query_index"]>=0}
    remaining_parts={r.get("query_index") for r in chosen if type(r.get("query_index")) is int and r["query_index"]>=0}
    if (linked and len(chosen)!=len(originals)) or (p["kind"]=="complex" and not parts<=remaining_parts):
        chosen=[];used=0
    # No forced k reduction at the answer stage; per-part coverage is decided during retrieval.
    stats={"kind":p["kind"],"context_chars_before":sum(len(r["content"]) for r in originals),
           "context_chars_after":used,"source_count_before":len(originals),"source_count_after":len(chosen),
           "sentence_limit":p["sentence_limit"],"max_output_tokens":p["max_output_tokens"],
           "selected_source_ids":[str(r["id"]) for r in chosen]}
    return {**state,"evidence":chosen,"answer_policy":p},p["max_output_tokens"],stats

def reasoning_kwargs(p):
    # Only explicitly configured, provider-verified model IDs. No model-name guessing.
    configured=os.getenv("RAG_REASONING_EFFORT_MODEL","")
    if not configured:return {}
    if configured!=os.getenv("CHAT_MODEL") or not p:
        raise ValueError("reasoning effort requires matching verified model and adaptive policy")
    return {"reasoning_effort":p["reasoning_effort"]}
