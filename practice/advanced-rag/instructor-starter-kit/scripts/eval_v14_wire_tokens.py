"""Public tokenizer measurement, no provider calls, on fixed synthetic shape."""
import json,os
from pathlib import Path
from unittest.mock import patch
from api.index import build_messages
from api.rag_lcel import CONTRACT,RagAnswer
from scripts.compact_answer import CompactAnswer,compact_messages,dump,decode
from scripts.lean_answer import LeanAnswer,messages,decode_lean
from scripts.eval_v9_baseline import shape_fixture

def main():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1":raise RuntimeError("explicit CI evaluation only")
    import tiktoken
    enc=tiktoken.get_encoding("o200k_base")
    count=lambda x:len(enc.encode(x,disallowed_special=()))
    state,ref=shape_fixture()
    decoded=decode(ref,state)
    short={"d":"A","s":[{"t":x["text"],"r":x["sources"]} for x in ref["sentences"]]}
    if not (decode_lean(short,state)==decoded):raise AssertionError("scripts/eval_v14_wire_tokens.py:19 check failed")
    def measure(msgs,schema,output):
        i=sum(count(x[1]) for x in msgs)+count(dump(schema.model_json_schema()))
        o=count(dump(output))
        return {"input_and_schema_tokens":i,"reference_output_tokens":o,"serialized_total_tokens":i+o,
                "estimated_remaining_output_with_96_reserve":max(0,800-i-96)}
    with patch.dict(os.environ,{"RAG_DB_BACKEND":"postgres","RAG_DATA_MODE":"legacy","RAG_LEAN_PACKED":"0"}):
        old=build_messages(state)
        old=[(old[0][0],old[0][1]+CONTRACT),old[1]]
        out={"legacy":measure(old,RagAnswer,decoded.model_dump()),"compact":measure(compact_messages(state),CompactAnswer,ref),
             "lean":measure(messages(state),LeanAnswer,short)}
        with patch.dict(os.environ,{"RAG_LEAN_PACKED":"1"}):out["packed"]=measure(messages(state),LeanAnswer,short)
    from scripts.budget_windows import compact_state
    window_state={**state,"question":"청색 기록표의 확인 요일은? 청색 기록표의 보관 위치는? 청색 기록표의 확인 담당은?"}
    with patch.dict(os.environ,{"RAG_LEAN_PACKED":"1"}):
        before=measure(messages(window_state),LeanAnswer,short)
        after_state=compact_state(window_state)
        after=measure(messages(after_state),LeanAnswer,short)
    if not ([r["id"] for r in after_state["evidence"]]==[r["id"] for r in window_state["evidence"]]):raise AssertionError("scripts/eval_v14_wire_tokens.py:37 check failed")
    if not (all(r["content"] in old["content"] for r,old in zip(after_state["evidence"],window_state["evidence"]))):raise AssertionError("scripts/eval_v14_wire_tokens.py:38 check failed")
    if not (all(s["t"] in r["content"] for s,r in zip(short["s"],after_state["evidence"]))):raise AssertionError("scripts/eval_v14_wire_tokens.py:39 check failed")
    window={"before":before,"after":after,"context_chars_before":sum(len(r["content"]) for r in window_state["evidence"]),
            "context_chars_after":sum(len(r["content"]) for r in after_state["evidence"]),"all_fixture_facts_retained":True,
            "scope":"separate explicit-part synthetic question; no real answer generated"}
    variations=[]
    for copies in (1,3,10,30):
        for protected in (False,True):
            rows=[{**r,"content":sentence["text"]+" "+("별도 가상 교육 기록이다. "*copies)+(" 다만 예외 조건 3개가 있다." if protected else "")} for r,sentence in zip(state["evidence"],ref["sentences"])]
            s={**window_state,"evidence":rows}
            with patch.dict(os.environ,{"RAG_LEAN_PACKED":"1"}):
                initial=measure(messages(s),LeanAnswer,short)
                reduced=compact_state(s)
                final=measure(messages(reduced),LeanAnswer,short)
            if not ([r["id"] for r in rows]==[r["id"] for r in reduced["evidence"]]):raise AssertionError("scripts/eval_v14_wire_tokens.py:52 check failed")
            if not (all(x["t"] in r["content"] for x,r in zip(short["s"],reduced["evidence"]))):raise AssertionError("scripts/eval_v14_wire_tokens.py:53 check failed")
            if protected:
                if not (reduced==s):raise AssertionError("scripts/eval_v14_wire_tokens.py:54 check failed")
            variations.append({"copies":copies,"protected":protected,"before":initial,"after":final,"serialized_plus_reserve_fits":final["serialized_total_tokens"]+96<=800})
    report={"window_variations":variations,"window_comparison":window,"scope":"synthetic same-size fixture; o200k_base serialized string counts, not provider framing, reasoning or billed usage",
            "encoding":"o200k_base","selected_chunks":3,"context_chars":1521,"reference_citation_roundtrip":True,
            "historical_live_total":2921,"historical_comparable":False,"measurements":out,"promotion_allowed":False}
    Path("public-wire-tokens.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
