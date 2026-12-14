"""Opt-in estimated chat budget. Provider framing and usage remain authoritative."""
import os
from scripts.lean_answer import LeanAnswer,messages
LIMIT=800
RESERVE=96
MIN_OUTPUT=96

def enabled():
    return os.getenv("RAG_CHAT_BUDGET_800")=="1"

def validate():
    if not enabled():return
    if (os.getenv("RAG_ANSWER_CHAIN","legacy").strip().lower()!="lcel"
        or os.getenv("RAG_COMPACT_ANSWER")!="1" or os.getenv("RAG_LEAN_ANSWER")!="1"
        or os.getenv("RAG_PERSONAL_SEMANTIC_HOP")=="1"):
        raise ValueError("800 budget requires lean LCEL and semantic planner off")
    if not os.getenv("RAG_BUDGET_TOKENIZER_MODEL") or os.getenv("RAG_BUDGET_TOKENIZER_MODEL")!=os.getenv("CHAT_MODEL"):
        raise ValueError("explicit model/tokenizer match required")
    if not os.getenv("RAG_LOCAL_TOKENIZER_JSON"):raise ValueError("local tokenizer required")

def count_text(text):
    from scripts.compact_answer import local_tokenizer
    return len(local_tokenizer(os.environ["RAG_LOCAL_TOKENIZER_JSON"]).encode(text,add_special_tokens=False).ids)

def estimate(state,count=count_text):
    from scripts.compact_answer import dump
    msgs=messages(state,extractive=os.getenv("RAG_GROUNDING_MODE","rules").strip().lower()=="extractive",token_counter=count)
    return sum(count(x[1]) for x in msgs)+count(dump(LeanAnswer.model_json_schema()))

def allocate(state,cap,stats,count=count_text):
    if not enabled():return state,cap,stats
    validate()
    if (state.get("usage") or {}).get("llm_calls",0):
        raise ValueError("unexpected prior chat call")
    if not state.get("evidence"):return state,cap,stats
    input_est=estimate(state,count)
    window_stats={}
    if LIMIT-RESERVE-input_est<MIN_OUTPUT and os.getenv("RAG_BUDGET_WINDOW_COMPACT")=="1":
        from scripts.budget_windows import compact_state
        candidate=compact_state(state)
        reduced=estimate(candidate,count)
        if reduced<input_est:
            window_stats={"input_before_window":input_est,"context_chars_before":sum(len(r["content"]) for r in state["evidence"]),
                          "context_chars_after":sum(len(r["content"]) for r in candidate["evidence"]),
                          "window_policy":"contiguous_lexical_review_candidate"}
            state=candidate;input_est=reduced
    remaining=LIMIT-RESERVE-input_est
    fits=min(cap,remaining)>=MIN_OUTPUT
    stats={**stats,"chat_budget":{"limit":LIMIT,"input_estimate":input_est,
        "framing_reserve":RESERVE,**window_stats,"method":"local_tokenizer_estimate_not_provider_count",
        "remaining_output":max(0,remaining),"status":"ESTIMATE_FITS" if fits else "ESTIMATE_EXCEEDS"}}
    if not fits:
        return {**state,"evidence":[]},cap,stats
    cap=min(cap,remaining)
    stats["max_output_tokens"]=cap
    return state,cap,stats
