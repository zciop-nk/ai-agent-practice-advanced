"""Public-only token serialization comparisons; no provider billing claim."""
from unittest.mock import patch
import os
from scripts.lean_answer import LeanAnswer,messages
from scripts.compact_answer import dump
from scripts.total_chat_budget import LIMIT,RESERVE,MIN_OUTPUT
from scripts.budget_windows import compact_state

def packed_input_tokens(question,rows,count):
    state={"question":question,"evidence":rows}
    with patch.dict(os.environ,{"RAG_LEAN_PACKED":"1"}):
        return sum(count(x[1]) for x in messages(state,token_counter=count))+count(dump(LeanAnswer.model_json_schema()))

def measure(question,rows,source,gold,count):
    state={"question":question,"evidence":rows}
    with patch.dict(os.environ,{"RAG_LEAN_PACKED":"0"}):
        plain=sum(count(x[1]) for x in messages(state,token_counter=count))+count(dump(LeanAnswer.model_json_schema()))
    with patch.dict(os.environ,{"RAG_LEAN_PACKED":"1"}):
        packed=sum(count(x[1]) for x in messages(state,token_counter=count))+count(dump(LeanAnswer.model_json_schema()))
        reduced=compact_state(state)
        window=sum(count(x[1]) for x in messages(reduced,token_counter=count))+count(dump(LeanAnswer.model_json_schema()))
    # Evaluate budget fit AND retained gold; never conflate a smaller prompt with success.
    def result(n,evidence):
        hit=any(r["source"]==source and any(a in r["content"] for a in gold) for r in evidence)
        fits=n+RESERVE+MIN_OUTPUT<=LIMIT
        return {"input_and_schema_tokens":n,"estimated_fit":fits,"gold_retained":hit,"fit_and_gold":fits and hit}
    return {"lean":result(plain,rows),"packed":result(packed,rows),
        "packed_window":result(window,reduced["evidence"])}
