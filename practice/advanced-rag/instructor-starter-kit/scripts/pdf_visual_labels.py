"""Public visual annotations and table/chart conflict quarantine; review only."""
import re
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
def quarantine(pages,figures,height):
    for p in pages:
        if p["page"]!=1:continue
        for t in p["tables"]:
            l,b,r,u=t["bbox_top_origin"]
            area=(r-l)*(u-b)
            if area<=0:raise ValueError("invalid table area")
            conflict=False
            for fig in figures:
                x,y,X,Y=fig["bar_bounds_pdf"];top=height-Y;bottom=height-y
                overlap=max(0,min(r,X)-max(l,x))*max(0,min(u,bottom)-max(b,top))
                if overlap>=.5*min(area,(X-x)*(Y-y)):conflict=True
            t["classification"]="CHART_CONFLICT_REVIEW" if conflict else "TABLE_CANDIDATE"
    return pages
