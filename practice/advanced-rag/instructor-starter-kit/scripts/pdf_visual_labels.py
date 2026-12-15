"""Public visual annotations and table/chart conflict quarantine; review only."""
import math,re
# Independently read from original page render (scale 1.7, top-origin PDF points).
# Sample points and literal cell text; not full-table accuracy.
ANNOTATIONS=[
 (140,220,"Anaemia"),(304,220,"Common"),(392,220,"Common"),(480,220,"Common"),
 (140,232,"Thrombocytopenia"),(304,232,"Uncommon"),(392,232,"Uncommon"),(480,232,"Common"),
 (140,300,"Angioedema"),(304,300,"Not known"),(392,300,"Not known"),(480,300,"Not known"),
 (140,713,"Alanine aminotransferase increased"),(304,713,"Uncommon"),(392,713,"Uncommon"),(480,713,"Common")]
def visual_labels(pages):
    cells=[c for p in pages if p["page"]==1 for t in p["tables"] for c in t["cells"]]
    out=[]
    for x,y,text in ANNOTATIONS:
        hits=[c for c in cells if c["bbox_top_origin"][0]<x<c["bbox_top_origin"][2] and c["bbox_top_origin"][1]<y<c["bbox_top_origin"][3]]
        match=len(hits)==1 and re.sub(r"\s+"," ",hits[0]["text"]).strip()==text
        out.append({"point":[x,y],"expected":text,"match":match})
    return {"matched":sum(x["match"] for x in out),"total":len(out),"items":out}
def quarantine(pages,figures,height,*,page_number=1):
    """Explicit per-page geometry; never apply page one bounds elsewhere."""
    if not math.isfinite(height) or height<=0 or type(page_number) is not int or page_number<1:
        raise ValueError("invalid page height or number")
    for p in pages:
        if p["page"]!=page_number:continue
        for t in p["tables"]:
            l,b,r,u=t["bbox_top_origin"]
            area=(r-l)*(u-b)
            if not all(math.isfinite(v) for v in (l,b,r,u)) or not l<r or not b<u:
                raise ValueError("invalid table area")
            conflict=False
            for fig in figures:
                x,y,X,Y=fig["bar_bounds_pdf"]
                if not all(math.isfinite(v) for v in (x,y,X,Y)) or not x<X or not 0<=y<Y<=height:
                    raise ValueError("invalid figure bounds")
                top=height-Y;bottom=height-y
                overlap=max(0,min(r,X)-max(l,x))*max(0,min(u,bottom)-max(b,top))
                if overlap>=.5*min(area,(X-x)*(Y-y)):conflict=True
            t["classification"]="CHART_CONFLICT_REVIEW" if conflict else "TABLE_CANDIDATE"
    return pages

def candidate_counts(pages):
    """Do not count chart conflicts as accepted table candidates."""
    tables=[t for p in pages for t in p["tables"]]
    accepted=[t for t in tables if t.get("classification")=="TABLE_CANDIDATE"]
    conflicts=[t for t in tables if t.get("classification")=="CHART_CONFLICT_REVIEW"]
    return {"raw_table_count":len(tables),"raw_cell_count":sum(len(t["cells"]) for t in tables),
        "candidate_table_count":len(accepted),"candidate_cell_count":sum(len(t["cells"]) for t in accepted),
        "chart_conflict_count":len(conflicts),"unclassified_count":len(tables)-len(accepted)-len(conflicts)}
