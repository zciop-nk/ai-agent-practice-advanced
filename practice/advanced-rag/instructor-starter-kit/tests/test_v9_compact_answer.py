
import pytest
from scripts.compact_answer import CompactAnswer,compact_messages,decode,region_metrics
from scripts.answer_guard import check_quantities
from api.rag_lcel import validate_sources
def state():
    return {"question":"안전대 기준","evidence":[{"id":"a"*64+":1:0","source":"fixture.pdf","page":1,"content":"안전대 2개를 준비한다.","similarity":.9,"rank":1}]}
def test_alias_roundtrip_and_metadata_minimization():
    s=state()
    messages=compact_messages(s)
    assert s["evidence"][0]["id"] not in messages[1][1]
    assert "similarity" not in messages[1][1] and '"rank"' not in messages[1][1]
    a=decode({"decision":"ANSWER","sentences":[{"text":"안전대 2개를 준비한다.","sources":["S1"]}]},s)
    validate_sources(a,{s["evidence"][0]["id"]})
    check_quantities(a.answer,s["evidence"])
    assert a.citations==[s["evidence"][0]["id"]]
    assert region_metrics(messages,CompactAnswer)["regions"]["system"]["tokens"]>0
@pytest.mark.parametrize("text,ids",[("안전대 준비.",["S9"]),("안전대 준비. 다른 사실.",["S1"]),("안전대 준비 [출처: x]",["S1"]),("안전대 준비.",["S1","S1"])])
def test_compact_rejects_invalid_claim(text,ids):
    with pytest.raises(ValueError):decode({"decision":"ANSWER","sentences":[{"text":text,"sources":ids}]},state())
