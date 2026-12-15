"""보수적 선 기반 병합 셀과 비대칭 다단 읽기 순서 후보. 원문 변경 없음."""
from collections import defaultdict
import math

def axes(values,tol=1):
    result=[]
    for x in sorted(values):
        if not result or x-result[-1]>tol:result.append(x)
    return result

def covers(segments,lo,hi,tol=1):
    end=lo
    for a,b in sorted(segments):
        if b<end:continue
        if a>end+tol:return False
        end=max(end,b)
        if end>=hi-tol:return True
    return False

def ruled_cells(page,lines):
    if page.get("status")!="OK" or not 4<=len(lines)<=2000:return None
    h=defaultdict(list);v=defaultdict(list)
    for line in lines:
        if len(line)!=4 or not all(math.isfinite(x) for x in line):return None
        x,y,X,Y=line
        if abs(y-Y)<=1 and abs(x-X)>2:h[round((y+Y)/2)].append(tuple(sorted((x,X))))
        elif abs(x-X)<=1 and abs(y-Y)>2:v[round((x+X)/2)].append(tuple(sorted((y,Y))))
    xs=axes(v);ys=axes(h)
    if not 2<=len(xs)<=33 or not 2<=len(ys)<=33:return None
    def edge(groups,pos,lo,hi):
        return covers([seg for p,ss in groups.items() if abs(p-pos)<=1 for seg in ss],lo,hi)
    if not all((edge(h,ys[0],xs[0],xs[-1]),edge(h,ys[-1],xs[0],xs[-1]),edge(v,xs[0],ys[0],ys[-1]),edge(v,xs[-1],ys[0],ys[-1]))):return None
    nr,nc=len(ys)-1,len(xs)-1
    remaining={(r,c) for r in range(nr) for c in range(nc)}
    cells=[]
    while remaining:
        seed=min(remaining);group={seed};stack=[seed]
        while stack:
            r,c=stack.pop()
            for rr,cc,closed in ((r,c-1,edge(v,xs[c],ys[r],ys[r+1])),(r,c+1,edge(v,xs[c+1],ys[r],ys[r+1])),
                                (r-1,c,edge(h,ys[r],xs[c],xs[c+1])),(r+1,c,edge(h,ys[r+1],xs[c],xs[c+1]))):
                if (rr,cc) in remaining and (rr,cc) not in group and not closed:
                    group.add((rr,cc));stack.append((rr,cc))
        r0,r1=min(r for r,c in group),max(r for r,c in group)
        c0,c1=min(c for r,c in group),max(c for r,c in group)
        if len(group)!=(r1-r0+1)*(c1-c0+1):return None
        # A connected region with an internal full separator is ambiguous.
        if any(edge(v,xs[c],ys[r],ys[r+1]) for r in range(r0,r1+1) for c in range(c0+1,c1+1)):return None
        if any(edge(h,ys[r],xs[c],xs[c+1]) for r in range(r0+1,r1+1) for c in range(c0,c1+1)):return None
        remaining-=group
        cells.append({"row":nr-r1,"column":c0+1,"rowspan":r1-r0+1,"colspan":c1-c0+1,
                      "bbox_pdf":[xs[c0],ys[r0],xs[c1+1],ys[r1+1]],"region_indices":[]})
    for i,reg in enumerate(page.get("regions") or []):
        l,b,r,t=reg["bbox_pdf"]
        if r<=xs[0] or l>=xs[-1] or t<=ys[0] or b>=ys[-1]:continue
        hits=[c for c in cells if c["bbox_pdf"][0]-1<=l and c["bbox_pdf"][1]-1<=b and r<=c["bbox_pdf"][2]+1 and t<=c["bbox_pdf"][3]+1]
        if len(hits)!=1:return None
        hits[0]["region_indices"].append(i)
    for c in cells:
        c["region_indices"].sort(key=lambda i:(-page["regions"][i]["bbox_pdf"][3],page["regions"][i]["bbox_pdf"][0]))
    if len(cells)<2 or not any(c["region_indices"] for c in cells):return None
    return {"review_required":True,"cells":sorted(cells,key=lambda c:(c["row"],c["column"]))}

def column_candidate(page):
    regions=page.get("regions") or []
    if page.get("status")!="OK" or not 4<=len(regions)<=2000:return None
    box=[r["bbox_pdf"] for r in regions]
    # Require an unambiguous gutter with at least two regions on both sides.
    left=min(b[0] for b in box);right=max(b[2] for b in box)
    if right-left<100:return None
    candidates=[]
    for x in sorted({b[2] for b in box}):
        L=[i for i,b in enumerate(box) if b[2]<=x+1]
        R=[i for i,b in enumerate(box) if b[0]>=x+20]
        if len(L)<2 or len(R)<2:continue
        other=set(range(len(box)))-set(L)-set(R)
        top=min(max(box[i][3] for i in L),max(box[i][3] for i in R))
        bottom=max(min(box[i][1] for i in L),min(box[i][1] for i in R))
        if top<=bottom:continue
        if any(box[i][1]<top and box[i][3]>bottom for i in other):continue
        gap=min(box[i][0] for i in R)-max(box[i][2] for i in L)
        candidates.append((len(L)+len(R),gap,L,R,other,top,bottom))
    if not candidates:return None
    _,_,L,R,other,top,bottom=max(candidates,key=lambda x:(x[0],x[1]))
    order=lambda ids:sorted(ids,key=lambda i:(-box[i][3],box[i][0]))
    return {"review_required":True,"columns":[order(L),order(R)],
            "reading_order":order([i for i in other if box[i][1]>=top])+order(L)+order(R)+order([i for i in other if box[i][3]<=bottom])}
