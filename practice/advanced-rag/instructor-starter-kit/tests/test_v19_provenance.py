from scripts.answer_evaluation import assess,fact_present
from scripts.extractive_recovery import recover
from scripts.multihop import merge_hops
import pytest

@pytest.mark.parametrize("answer",["확인 불가 [출처: ref-8개]","\x60재고 8개\x60","\x60\x60\x60\n재고 8개\n\x60\x60\x60"])
def test_metadata_is_not_fact(answer):
    assert not assess({"answer":answer},{"expected_facts":["8개"]})["rubric_pass"]

@pytest.mark.parametrize("fact,text,expected",[("8개","-8개",False),("-8개","8개",False),("-8개","-8개",True),("+8개","-8개",False)])
def test_numeric_signs(fact,text,expected):
    assert fact_present(fact,text)==expected

def test_recovery_checks_full_selected_source():
    short="점검표 확인 요일은 수요일이다."
    row={"id":"a","content":short}
    state={"question":"점검표 확인 요일은?","evidence":[row],"verification_evidence":[{**row,"content":short+" 다만 예외가 있다."}]}
    assert recover(state) is None
    state["verification_evidence"]=[row]
    assert recover(state)["decision"]=="PARTIAL"

def test_linked_duplicate_preserves_distinct_page():
    a={"id":"a","source":"f","page":1,"content":"VPN-01 참조: VPN-02"}
    b={"id":"b","source":"f","page":2,"content":"VPN-02 결과"}
    c={**b,"id":"c","page":3}
    assert [r["id"] for r in merge_hops([a],[b,c],{"query":"vpn-02","source_id":"a"},4)]==["a","b","c"]
