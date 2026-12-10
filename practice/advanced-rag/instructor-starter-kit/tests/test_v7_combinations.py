
from scripts.eval_v7_combinations import evaluate
def test_combinations_are_local_and_linked_case_preserves_both_pages():
    result=evaluate()
    assert result["external_calls"]==0 and not result["live_promotion_allowed"]
    assert set(result["sets"])=={"development","challenge","linked"}
    assert all(len(p)==6 for p in result["sets"].values())
    linked=result["sets"]["linked"]["linked_hop"]["cases"]
    assert linked[0]["metrics"]["recall"]==1 and linked[0]["hop_status"]=="COMPLETE"
    assert linked[1]["metrics"]["returned_any"] is False
    assert linked[2]["metrics"]["returned_any"] is False
    assert linked[2]["hop_status"]=="AMBIGUOUS_REFERENCE"
