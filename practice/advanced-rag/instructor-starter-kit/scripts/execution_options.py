"""Validate explicitly enabled execution features before any paid provider request."""
import os

def validate_live_options():
    env=os.environ
    on=lambda key:env.get(key)=="1"
    chain=env.get("RAG_ANSWER_CHAIN","legacy").strip().lower()
    if chain not in ("legacy","lcel"):raise ValueError("invalid answer chain")
    if any(on(k) for k in ("RAG_LEAN_ANSWER","RAG_ADAPTIVE_ANSWER","RAG_SENTENCE_EVIDENCE","RAG_LEAN_PACKED","RAG_CHAT_BUDGET_800","RAG_BUDGET_WINDOW_COMPACT")):
        if chain!="lcel" or not on("RAG_COMPACT_ANSWER"):raise ValueError("compact LCEL required")
    if on("RAG_LEAN_PACKED") and not on("RAG_LEAN_ANSWER"):raise ValueError("packed requires lean")
    if on("RAG_BUDGET_WINDOW_COMPACT") and not on("RAG_CHAT_BUDGET_800"):raise ValueError("window requires budget")
    from scripts.total_chat_budget import validate
    validate()
    if on("RAG_CHAT_BUDGET_800"):
        from scripts.compact_answer import local_tokenizer
        local_tokenizer(env["RAG_LOCAL_TOKENIZER_JSON"])
    if chain=="lcel":
        mode=env.get("RAG_GROUNDING_MODE","rules").strip().lower()
        if mode not in ("rules","extractive","local_nli"):raise ValueError("invalid grounding mode")
        if mode=="local_nli":
            from pathlib import Path
            policy=env.get("RAG_NLI_POLICY","single")
            if policy not in ("single","agreement"):raise ValueError("invalid NLI policy")
            paths=[Path(env["RAG_LOCAL_NLI_DIR"]).resolve()]
            if policy=="agreement":paths.append(Path(env["RAG_LOCAL_NLI_SECOND_DIR"]).resolve())
            if len(set(paths))!=len(paths) or any(not (p/"config.json").is_file() for p in paths):raise ValueError("local NLI checkpoints required")
