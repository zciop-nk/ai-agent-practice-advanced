from scripts.multihop import bridge_status
from rag_quality_v4.planning import plan
from agentic.recovery import should_retry
from scripts.eval_v14_nli_ensemble import evaluate,independent

def row(id,text):
    return {"id":id,"source":"fixture","page":1,"content":text}

def test_reference_must_belong_to_anchor_sentence():
    assert bridge_status("VPN-01 참조",[row("a","VPN-01 기록이다. VPN-03 참조: VPN-02")])[0]=="NO_REFERENCE"
    assert bridge_status("VPN-01 참조",[row("a","VPN-01과 VPN-03 참조: VPN-02")])[0]=="NO_REFERENCE"
    assert bridge_status("VPN-01 VPN-03 참조",[row("a","VPN-01 참조: VPN-02")])[0]=="AMBIGUOUS_REFERENCE"
    assert bridge_status("VPN-01 참조",[row("a","VPN-01의 참조: VPN-02")])[0]=="LINK_FOUND"

def test_no_inherited_wrong_subject_or_repeat_empty_search():
    tasks=plan("VPN-01의 기록 담당, VPN-02 보관 장소 알려줘")
    assert len(tasks)==2 and "VPN-01" not in tasks[1].query
    assert not should_retry({"status":"EMPTY"},"교육 기록","교육 기록")
    assert should_retry({"status":"EMPTY"},"기록 담당은?","VPN-01의 기록 담당은?")
    assert should_retry({"status":"FAILED","error":{"retryable":True}},"교육 기록","교육 기록")
    assert not should_retry({"status":"FAILED","error":{"retryable":False}},"교육 기록","교육 기록")

def test_independent_balanced_nli_and_agreement():
    rows=[{"guid":str(g)+"-"+str(i),"label":g} for g in range(3) for i in range(70)]
    assert len(independent(rows))==120
    gold=[{"label":0},{"label":1},{"label":2}]
    e={"entailment":.96,"neutral":.02,"contradiction":.02}
    n={"entailment":.02,"neutral":.96,"contradiction":.02}
    c={"entailment":.02,"neutral":.02,"contradiction":.96}
    result=evaluate(gold,[e,e,c],[e,n,c])
    assert result["both_support"]["true_support_rate"]==1
    assert result["both_support"]["false_support_rate"]==0
    assert result["promotion_allowed"] is False
