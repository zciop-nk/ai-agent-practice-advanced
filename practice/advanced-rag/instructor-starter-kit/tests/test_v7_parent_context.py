
from scripts.neighbor_context import adjacent_ids,expand,parent_manifest
from rag_quality_v4.layout import layout_details
def test_adjacent_context_uses_existing_ids_and_verified_overlap():
    sha="a"*64
    a={"id":sha+":1:0","page":1,"source":"f.pdf","content":"A"*800+"B"*200}
    b={"id":sha+":1:800","page":1,"source":"f.pdf","content":"B"*200+"C"*100}
    wrong={**b,"source":"other.pdf"}
    assert adjacent_ids(a)==[b["id"]]
    assert parent_manifest([a,b])[a["id"]]==[b["id"]]
    assert expand([a],[wrong])==[a]
    assert expand([a],[b])[-1]["context_parent_of"]==a["id"]
    assert expand([a],[b],max_chars=1000)==[a]
def test_layout_review_only():
    regions=[{"text":str(i),"bbox_pdf":box} for i,box in enumerate([[0,100,30,110],[100,100,130,110],[0,80,30,90],[100,80,130,90]])]
    page={"status":"OK","regions":regions}
    assert layout_details(page,[[0,95,130,95],[60,80,60,110]],[])["review_required"]
    assert len(layout_details(page,[[0,95,130,95],[60,80,60,110]],[])["table_cells"])==4
    page={"status":"OK","regions":[{"text":"그림 1 설명","bbox_pdf":[10,50,80,60]}]}
    assert layout_details(page,[],[[0,65,100,120]])["image_caption_candidates"][0]["caption_region_index"]==0
