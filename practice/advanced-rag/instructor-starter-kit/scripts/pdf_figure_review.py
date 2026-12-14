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
    x,y,X,Y=label["bbox_pdf"]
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
        # pdfminer coordinates y0/y1 are bottom-origin, matching native text bounds.
        shapes=[*page.rects,*page.curves]
        return candidates(regions,shapes,float(page.height))
