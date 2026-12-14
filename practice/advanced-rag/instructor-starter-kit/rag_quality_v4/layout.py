"""Local-only, conservative PDF layout provenance and geometry-confirmed drop cap repair."""
from __future__ import annotations
import re
from pathlib import Path

NOTE = re.compile(r"DROP_CAP_SPLIT: large '([A-Z])' .*? before '([a-z]+)'")

def repair_dropcaps(text: str, notes: list[str]):
    edits = []
    for note in dict.fromkeys(notes):
        m = NOTE.search(note)
        if not m:
            continue
        letter, word = m.groups()
        pattern = re.compile(r"(?<![A-Za-z])"+re.escape(letter)+r"[ \t]+"+re.escape(word)+r"(?![A-Za-z])")
        hits = list(pattern.finditer(text))
        if len(hits) != 1:
            continue
        h = hits[0]
        edit={"start":h.start(),"end":h.end(),"before":h.group(),"after":letter+word}
        if any(edit["start"]<e["end"] and e["start"]<edit["end"] for e in edits):
            continue
        edits.append(edit)
    result = text
    for edit in sorted(edits,key=lambda x:x["start"],reverse=True):
        result=result[:edit["start"]]+edit["after"]+result[edit["end"]:]
    return result, sorted(edits,key=lambda x:x["start"])

def pdf_line_regions(path: Path):
    """Preserve native order; return PDF-coordinate bounds, never silently reorder columns."""
    import pypdfium2 as pdfium
    doc=pdfium.PdfDocument(path)
    pages=[]
    try:
        for i in range(len(doc)):
            page=doc[i]; tp=None
            try:
                tp=page.get_textpage()
                text=tp.get_text_range()
                if len(text)!=tp.count_chars():
                    pages.append({"page":i+1,"status":"INDEX_MISMATCH","regions":[],"backtracks":None})
                    continue
                regions=[]
                geometry_errors=0
                for m in re.finditer(r"[^\r\n]+",text):
                    boxes=[]
                    for j in range(m.start(),m.end()):
                        if text[j].isspace():
                            continue
                        try:
                            b=tp.get_charbox(j)
                        except Exception:
                            geometry_errors+=1
                        else:
                            if b[2]>b[0] and b[3]>b[1]:
                                boxes.append(b)
                    if not boxes:
                        continue
                    bounds=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)]
                    regions.append({"raw_start":m.start(),"raw_end":m.end(),"text":m.group(),"bbox_pdf":[round(v,2) for v in bounds]})
                backtracks=sum(b["bbox_pdf"][3]-a["bbox_pdf"][3]>20 for a,b in zip(regions,regions[1:]))
                pages.append({"page":i+1,"status":"OK" if not geometry_errors else "GEOMETRY_PARTIAL",
                    "geometry_errors":geometry_errors,"page_bbox_pdf":list(page.get_bbox()),"regions":regions,"backtracks":backtracks})
            finally:
                if tp is not None:tp.close()
                page.close()
    finally:
        doc.close()
    return pages

def matched_region(excerpt: str, regions):
    """Only return unique exact native-line match, never invented PDF boxes."""
    def norm(s):return re.sub(r"\s+","",s)
    key=norm(excerpt)
    matches=[r for r in regions if key and key==norm(r["text"])]
    return matches[0]["bbox_pdf"] if len(matches)==1 else None


def review_geometry(page):
    """Report possible structural review signals, not a reading-order reconstruction."""
    regions=page.get("regions") or []
    if page.get("status")!="OK" or not regions:
        return {"status":"UNAVAILABLE","possible_parallel_lines":0,"possible_separated_columns":False}
    pairs=0
    # Count separated line boxes with vertically overlapping centres; do not infer table cells.
    for i,a in enumerate(regions):
        x1,y1,x2,y2=a["bbox_pdf"]
        for b in regions[i+1:]:
            X1,Y1,X2,Y2=b["bbox_pdf"]
            shared=min(y2,Y2)-max(y1,Y1)
            h=min(y2-y1,Y2-Y1)
            gap=max(X1-x2,x1-X2)
            if h>0 and shared/h>=0.5 and gap>=20:
                pairs+=1
    return {"status":"REVIEW_REQUIRED" if pairs or page.get("backtracks") else "NO_SIGNAL",
            "possible_parallel_lines":pairs,"possible_separated_columns":pairs>=2,
            "reading_order_backtracks":page.get("backtracks"),
            "limitations":"geometry-only; column/table/image associations require review"}

def matched_excerpt_regions(excerpt, regions, max_lines=8):
    """Unique contiguous native-line match; return individual line boxes.
    Never interpolate a partial line or join unrelated column regions.
    """
    if not 1<=max_lines<=16:
        raise ValueError("invalid region window")
    def norm(text):return re.sub(r"\s+","",text)
    target=norm(excerpt)
    if not target:return None
    matches=[]
    for i in range(len(regions)):
        text=""
        for j in range(i,min(i+max_lines,len(regions))):
            text+=norm(regions[j]["text"])
            if not target.startswith(text):
                break
            if text==target:
                matches.append(regions[i:j+1])
                break
    if len(matches)!=1:return None
    selected=matches[0]
    # Overlapping horizontal line boxes may represent unrelated columns.
    if len(selected)>1 and review_geometry({"status":"OK","regions":selected,"backtracks":0})["possible_parallel_lines"]:
        return None
    return [r["bbox_pdf"] for r in selected]

def propose_grid(page,*,x_tolerance=12,y_tolerance=7):
    """Conservative rectangular grid *candidate* from native line boxes.
    No automatic table or column classification. Preserve original line indices.
    """
    regions=page.get("regions") or []
    unavailable={"status":"REVIEW_REQUIRED","rows":[],"reason":"ambiguous_or_unavailable"}
    if page.get("status")!="OK" or not 4<=len(regions)<=2000:
        return unavailable
    import math
    for r in regions:
        box=r.get("bbox_pdf")
        if not isinstance(box,(list,tuple)) or len(box)!=4 or not all(type(x) in (int,float) and math.isfinite(x) for x in box) or box[0]>=box[2] or box[1]>=box[3]:
            return unavailable
    rows=[]
    for idx in sorted(range(len(regions)),key=lambda i:(-regions[i]["bbox_pdf"][3],regions[i]["bbox_pdf"][0])):
        top=regions[idx]["bbox_pdf"][3]
        if not rows or abs(rows[-1][0]-top)>y_tolerance:
            rows.append((top,[idx]))
        else:rows[-1][1].append(idx)
    grid=[sorted(indices,key=lambda i:regions[i]["bbox_pdf"][0]) for _,indices in rows]
    if len(grid)<2 or len(grid[0])<2 or any(len(row)!=len(grid[0]) for row in grid):
        return unavailable
    anchors=[regions[i]["bbox_pdf"][0] for i in grid[0]]
    for row in grid:
        if any(abs(regions[i]["bbox_pdf"][0]-x)>x_tolerance for i,x in zip(row,anchors)):
            return unavailable
        if any(regions[a]["bbox_pdf"][2]+2>regions[b]["bbox_pdf"][0] for a,b in zip(row,row[1:])):
            return unavailable
    return {"status":"GRID_CANDIDATE","review_required":True,
            "rows":[[{"region_index":i,"text":regions[i]["text"],"bbox_pdf":regions[i]["bbox_pdf"]} for i in row] for row in grid],
            "reason":"aligned_rows_and_columns_not_semantically_classified"}

def classify_layout_candidate(page, *, ruling_lines=None):
    """명시적 구분선과 행·열 정렬을 확인한다. 모든 결과는 검토 후보이다."""
    grid=propose_grid(page)
    if grid["status"]!="GRID_CANDIDATE":
        return {"kind":"UNRESOLVED","review_required":True}
    if not ruling_lines:
        return {"kind":"ALIGNED_GRID_OR_COLUMNS","review_required":True,"grid":grid["rows"]}
    import math
    lines=[x for x in ruling_lines if isinstance(x,(tuple,list)) and len(x)==4 and
           all(type(v) in (int,float) and math.isfinite(v) for v in x)]
    rows=grid["rows"]
    left=min(c["bbox_pdf"][0] for row in rows for c in row)
    right=max(c["bbox_pdf"][2] for row in rows for c in row)
    bottom=min(c["bbox_pdf"][1] for row in rows for c in row)
    top=max(c["bbox_pdf"][3] for row in rows for c in row)
    horizontal=[(a+b)/2 for x,a,y,b in lines if abs(a-b)<=1 and min(x,y)<=left+2 and max(x,y)>=right-2]
    vertical=[(a+b)/2 for a,x,b,y in lines if abs(a-b)<=1 and min(x,y)<=bottom+2 and max(x,y)>=top-2]
    def crosses(gaps,positions):
        return all(any(lo-1<=p<=hi+1 for p in positions) for lo,hi in gaps)
    row_gaps=[(max(c["bbox_pdf"][3] for c in lower),min(c["bbox_pdf"][1] for c in upper)) for upper,lower in zip(rows,rows[1:])]
    col_gaps=[(max(row[i]["bbox_pdf"][2] for row in rows),min(row[i+1]["bbox_pdf"][0] for row in rows)) for i in range(len(rows[0])-1)]
    table=all(lo<=hi for lo,hi in row_gaps+col_gaps) and crosses(row_gaps,horizontal) and crosses(col_gaps,vertical)
    return {"kind":"RULED_TABLE_CANDIDATE" if table else "ALIGNED_GRID_OR_COLUMNS","review_required":True,"grid":rows}

def native_ruling_lines(path):
    """직접 그려진 축 정렬 stroke 후보만 읽는다. 회전/변환/폼은 보수적으로 제외한다."""
    from pypdf import PdfReader
    from pypdf.generic import ContentStream
    import math
    result={}
    reader=PdfReader(path)
    for i,page in enumerate(reader.pages,1):
        if page.rotation%360 or float(page.get("/UserUnit",1))!=1:
            result[i]=[]
            continue
        contents=page.get_contents()
        if contents is None:
            result[i]=[]
            continue
        ops=ContentStream(contents,reader).operations
        if len(ops)>100000:
            result[i]=[]
            continue
        # Transformed/clipped content cannot be mapped safely by this conservative parser.
        if any(op in (b"cm",b"W",b"W*") and (op!=b"cm" or list(args)!=[1,0,0,1,0,0]) for args,op in ops):
            result[i]=[]
            continue
        lines=[]; path_lines=[]; current=None; start=None
        def point(x,y):
            a,b=float(x),float(y)
            if not math.isfinite(a) or not math.isfinite(b):raise ValueError("invalid coordinate")
            return a,b
        def add(a,b):
            if a is not None and b is not None and ((abs(a[0]-b[0])<=1 and abs(a[1]-b[1])>=5) or (abs(a[1]-b[1])<=1 and abs(a[0]-b[0])>=5)):
                path_lines.append([*a,*b])
        for args,op in ops:
            if op==b"m":
                current=start=point(*args)
            elif op==b"l":
                target=point(*args);add(current,target);current=target
            elif op==b"re":
                x,y,w,h=map(float,args)
                corners=[point(x,y),point(x+w,y),point(x+w,y+h),point(x,y+h)]
                for a,b in zip(corners,corners[1:]+corners[:1]):add(a,b)
                current=start=corners[0]
            elif op==b"h":
                add(current,start);current=start
            elif op in (b"c",b"v",b"y"):
                current=point(*args[-2:])
            elif op in (b"S",b"s",b"B",b"B*",b"b",b"b*",b"f",b"F",b"f*",b"n"):
                if op in (b"s",b"b",b"b*"):add(current,start)
                if op in (b"S",b"s",b"B",b"B*",b"b",b"b*"):lines.extend(path_lines)
                path_lines=[];current=start=None
                if len(lines)>2000:break
        result[i]=lines if len(lines)<=2000 else []
    return result

def native_image_regions(path):
    """최상위 이미지 객체의 페이지 좌표. 중첩 Form 좌표는 확정하지 않는다."""
    import pypdfium2 as pdfium
    import math
    doc=pdfium.PdfDocument(path);out={}
    try:
        for i in range(len(doc)):
            page=doc[i]
            try:
                boxes=[]
                for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE],max_depth=1):
                    b=list(obj.get_bounds())
                    if len(b)==4 and all(math.isfinite(v) for v in b) and b[0]<b[2] and b[1]<b[3]:
                        boxes.append(b)
                    if len(boxes)>100:raise ValueError("image object budget exceeded")
                out[i+1]=boxes
            finally:page.close()
    finally:doc.close()
    return out

def layout_details(page, rulings, images):
    """표 셀·열 읽기 순서·이미지 설명의 검토 후보만 반환한다."""
    classified=classify_layout_candidate(page,ruling_lines=rulings)
    result={"kind":classified["kind"],"review_required":True,"table_cells":[],"column_order":[],"image_caption_candidates":[]}
    grid=classified.get("grid") or []
    if classified["kind"]=="RULED_TABLE_CANDIDATE":
        result["table_cells"]=[{"row":i+1,"column":j+1,**cell} for i,row in enumerate(grid) for j,cell in enumerate(row)]
    elif grid and review_geometry(page)["possible_separated_columns"] and not rulings:
        result["column_order"]=[[row[j]["region_index"] for row in grid] for j in range(len(grid[0]))]
    from .structure_v8 import ruled_cells,column_candidate
    result["merged_cell_candidate"]=ruled_cells(page,rulings)
    result["reading_order_candidate"]=column_candidate(page) if not rulings else None
    proposals=[]
    for image in images:
        l,b,r,t=image
        matches=[]
        for i,reg in enumerate(page.get("regions") or []):
            if not re.match(r"\s*(?:그림|사진|도표|figure|fig\.?)\s*\d+",reg["text"],re.I):continue
            x,y,X,Y=reg["bbox_pdf"]
            if 0<=b-Y<=40 and max(0,min(r,X)-max(l,x))>=.5*min(r-l,X-x):
                matches.append(i)
        if len(matches)==1:proposals.append({"image_bbox_pdf":image,"caption_region_index":matches[0]})
    # The same caption cannot be uniquely assigned to two adjacent images.
    from collections import Counter
    counts=Counter(p["caption_region_index"] for p in proposals)
    result["image_caption_candidates"]=[p for p in proposals if counts[p["caption_region_index"]]==1]
    return result
