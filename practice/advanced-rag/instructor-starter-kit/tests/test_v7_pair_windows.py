
import pytest
from scripts.pair_windows import premise_windows,reduce_windows
def test_long_evidence_keeps_original_text_and_claim():
    text="0123456789"*20
    windows=premise_windows(text,"claim",lambda p,q:len(p)+len(q)<=80)
    assert len(windows)>1 and all(len(w)+5<=80 for w in windows)
    assert all(w in text for w in windows)
    assert windows[0].startswith(text[:20]) and windows[-1].endswith(text[-20:])
    with pytest.raises(ValueError):premise_windows(text,"claim",lambda p,q:False)
def test_contradiction_cannot_be_outvoted():
    a={"entailment":.96,"neutral":.03,"contradiction":.01}
    b={"entailment":.02,"neutral":.02,"contradiction":.96}
    assert reduce_windows([a,b])==b
