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
    assert decode_lean(short,state)==decoded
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
    report={"scope":"synthetic same-size fixture; o200k_base serialized string counts, not provider framing, reasoning or billed usage",
            "encoding":"o200k_base","selected_chunks":3,"context_chars":1521,"reference_citation_roundtrip":True,
            "historical_live_total":2921,"historical_comparable":False,"measurements":out,"promotion_allowed":False}
    Path("public-wire-tokens.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
