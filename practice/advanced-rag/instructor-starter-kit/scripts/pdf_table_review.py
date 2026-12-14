"""Optional local PDF table review using pdfplumber; never used for automatic RAG ingestion."""
import math
from pathlib import Path

def review_tables(path:Path,*,max_pages=30):
    if not 1<=max_pages<=30:raise ValueError("invalid page limit")
    if path.stat().st_size>10_000_000:raise ValueError("PDF size limit")
    import pdfplumber
    out=[]
    with pdfplumber.open(path) as pdf:
        if not 1<=len(pdf.pages)<=max_pages:raise ValueError("PDF page limit")
        for page in pdf.pages:
            if len(page.chars)>50000 or len(page.edges)>2000:
                out.append({"page":page.page_number,"status":"BUDGET","tables":[]});continue
            tables=[]
            for t in page.find_tables():
                if len(t.cells)>1024 or len(tables)>=20:raise ValueError("table budget")
                matrix=t.extract()
                cells=[]
                for ri,row in enumerate(t.rows):
                    for ci,bbox in enumerate(row.cells):
                        if bbox is None:continue
                        if len(bbox)!=4 or not all(math.isfinite(v) for v in bbox):raise ValueError("invalid bounds")
                        x0,top,x1,bottom=bbox
                        if not x0<x1 or not top<bottom:raise ValueError("invalid bounds")
                        text=matrix[ri][ci] or ""
                        cells.append({"row":ri+1,"column":ci+1,"bbox_top_origin":list(bbox),"text":text})
                if cells:tables.append({"bbox_top_origin":list(t.bbox),"cells":cells,"rows":matrix,"review_required":True})
            out.append({"page":page.page_number,"status":"REVIEW_ONLY","tables":tables})
    return out

def upstream_label_match(pages):
    # Upstream fixture uses the largest table, with t[-2][-2] == "Uncommon".
    tables=[t for p in pages for t in p["tables"]]
    if not tables:return False
    t=max(tables,key=lambda t:len(t["cells"]))
    rows=t["rows"]
    return len(rows)>=2 and len(rows[-2])>=2 and (rows[-2][-2] or "").strip()=="Uncommon"

if __name__=="__main__":
    import argparse,json
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path);p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    if a.report.suffix.lower()!=".json" or a.report.resolve()==a.pdf.resolve():p.error("new JSON only")
    result=review_tables(a.pdf)
    with a.report.open("x",encoding="utf-8") as f:json.dump({"review_only":True,"pages":result},f,ensure_ascii=False,indent=2)
