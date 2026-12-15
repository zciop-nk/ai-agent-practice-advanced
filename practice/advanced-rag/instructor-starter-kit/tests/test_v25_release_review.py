from scripts.pdf_visual_labels import quarantine,visual_labels
from agentic.store import SqliteAgentStore,SupabaseAgentStore
import pytest

def test_status_rejected_before_any_store_access():
    for cls in (SqliteAgentStore,SupabaseAgentStore):
        obj=object.__new__(cls)
        with pytest.raises(ValueError,match="invalid terminal"):
            obj.end_call("r","c","BOGUS")

def test_chart_table_conflict_is_not_silent_table():
    table={"bbox_top_origin":[0,0,100,100],"cells":[]}
    pages=[{"page":1,"tables":[table]}]
    result=quarantine(pages,[{"bar_bounds_pdf":[10,10,90,90]}],100)
    assert result[0]["tables"][0]["classification"]=="CHART_CONFLICT_REVIEW"
    assert visual_labels(pages)["total"]==16 and visual_labels(pages)["matched"]==0
