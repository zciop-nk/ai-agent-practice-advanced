
from rag_quality_v4.structure_v8 import ruled_cells,column_candidate
def region(text,box):return {"text":text,"bbox_pdf":box}
def test_merged_header_from_real_separator_topology():
    page={"status":"OK","regions":[region("header",[20,75,80,85]),region("left",[5,25,40,35]),region("right",[60,25,90,35])]}
    lines=[[0,0,100,0],[0,50,100,50],[0,100,100,100],[0,0,0,100],[100,0,100,100],[50,0,50,50]]
    got=ruled_cells(page,lines)
    assert got["review_required"]
    assert [(c["row"],c["column"],c["colspan"]) for c in got["cells"]]==[(1,1,2),(2,1,1),(2,2,1)]
    assert got["cells"][0]["region_indices"]==[0]
    assert ruled_cells(page,lines[:-2]) is None
def test_uneven_columns_and_spanning_heading():
    page={"status":"OK","regions":[region("heading",[0,180,200,195]),region("l1",[0,140,80,150]),region("r1",[120,140,200,150]),region("l2",[0,120,75,130]),region("r2",[120,110,195,120]),region("l3",[0,100,70,110])]}
    got=column_candidate(page)
    assert got["reading_order"]==[0,1,3,5,2,4]
    assert got["review_required"]

def test_crossing_region_never_silently_assigned_to_table_cell():
    page={"status":"OK","regions":[region("crossing",[40,25,60,35]),region("header",[20,75,80,85])]}
    lines=[[0,0,100,0],[0,50,100,50],[0,100,100,100],[0,0,0,100],[100,0,100,100],[50,0,50,50]]
    assert ruled_cells(page,lines) is None

def test_spanning_body_blocks_ambiguous_column_order():
    page={"status":"OK","regions":[region("l1",[0,140,80,150]),region("r1",[120,140,200,150]),
        region("l2",[0,80,80,90]),region("r2",[120,80,200,90]),region("body",[0,110,200,120])]}
    assert column_candidate(page) is None
