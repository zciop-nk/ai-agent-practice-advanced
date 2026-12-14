"""Review-only vector bar-chart/caption candidates; never interpret chart values."""
import math,re
from collections import defaultdict

LABEL=re.compile(r"^\s*(?:figure|fig\.?|그림|도표)\s*\d+\s*[:：.]?\s*\S",re.I)

def candidates(regions,shapes,page_height):
    # Native filled axis-aligned bar rectangles, common baseline; bounded candidate only.
    if not math.isfinite(page_height) or page_height<=0 or len(shapes)>500 or len(regions)>2000:return []
    labels=[(i,r) for i,r in enumerate(regions) if LABEL.match(r["text"])]
    # Avoid associating a chart on a page with multiple explicit figure labels.
    if len(labels)!=1:return []
    index,label=labels[0]
    box=label.get("bbox_pdf")
    if not isinstance(box,(list,tuple)) or len(box)!=4 or not all(type(v) in (int,float) and math.isfinite(v) for v in box):return []
    x,y,X,Y=box
    if not x<X or not 0<=y<Y<=page_height:return []
    grouped=defaultdict(list)
    seen=set()
    for s in shapes:
        if not s.get("fill") or s.get("non_stroking_color") is None:continue
        try:l,b,r,t=(float(s[k]) for k in ("x0","y0","x1","y1"))
        except (KeyError,ValueError,TypeError):continue
        if not all(math.isfinite(v) for v in (l,b,r,t)) or not 4<=r-l<=60 or not 8<=t-b<=300:continue
        if b<0 or t>page_height or t>y or y-t>260:continue
        key=(round(l,2),round(b,2),round(r,2),round(t,2))
        if key in seen:continue
        seen.add(key);grouped[round(b/2)].append([l,b,r,t])
    possible=[]
    for key in grouped:
        bars=grouped[key]
        if not 3<=len(bars)<=50:continue
        bars=sorted(bars)
        if any(a[2]>b[0]+1 for a,b in zip(bars,bars[1:])):continue
        widths=[r-l for l,b,r,t in bars]
        if max(widths)>2*min(widths):continue
        box=[min(s[0] for s in bars),min(s[1] for s in bars),max(s[2] for s in bars),max(s[3] for s in bars)]
        if not 0<=y-box[3]<=140 or not box[0]<=(x+X)/2<=box[2] or box[2]-box[0]<60:continue
        possible.append({"caption_region_index":index,"caption_text":label["text"],"bar_bounds_pdf":box,"bar_count":len(bars),"review_required":True})
    return possible if len(possible)==1 else []

def review_page(path,regions):
    import pdfplumber
    with pdfplumber.open(path) as doc:
        page=doc.pages[0]
        shapes=[*page.rects,*page.curves]
        return candidates(regions,shapes,float(page.height))

def review_document(path,pages,*,max_pages=30):
    """Compare page-local geometry only on compatible unrotated coordinate systems."""
    import pdfplumber
    if not 1<=max_pages<=30 or path.stat().st_size>10_000_000:raise ValueError("PDF review budget")
    by_page={p["page"]:p for p in pages}
    if len(by_page)!=len(pages) or any(type(p["page"]) is not int for p in pages):
        raise ValueError("duplicate or invalid page geometry")
    result=[]
    with pdfplumber.open(path) as doc:
        if not 1<=len(doc.pages)<=max_pages or set(by_page)!=set(range(1,len(doc.pages)+1)):
            raise ValueError("page geometry mismatch")
        for i,page in enumerate(doc.pages,1):
            native=by_page[i];h=float(page.height);w=float(page.width)
            box=native.get("page_bbox_pdf")
            compatible=(native.get("status")=="OK" and page.rotation%360==0 and box is not None
                        and len(box)==4 and all(abs(a-b)<=.1 for a,b in zip(box,[0,0,w,h]))
                        and all(abs(float(a)-b)<=.1 for a,b in zip(page.bbox,[0,0,w,h])))
            if not compatible:
                result.append({"page":i,"status":"GEOMETRY_UNAVAILABLE","height":h,"figures":[]})
                continue
            if len(page.rects)+len(page.curves)>500 or len(native["regions"])>2000:
                result.append({"page":i,"status":"BUDGET","height":h,"figures":[]})
                continue
            figs=candidates(native["regions"],[*page.rects,*page.curves],h)
            result.append({"page":i,"status":"REVIEW_ONLY","height":h,"figures":figs})
    return result
