"""Public PDF parser smoke, not ground-truth layout accuracy. No credential or private files."""
import hashlib,json,tempfile,urllib.request
from pathlib import Path
from pypdf import PdfReader
from rag_quality_v4.layout import pdf_line_regions,native_ruling_lines,native_image_regions,layout_details

URL="https://raw.githubusercontent.com/jsvine/pdfplumber/af4c1b149d736e876197c345a6b0378d17b3d189/tests/pdfs/table-curves-example.pdf"
BLOB="3a309e81602011404e064b15817f2547a7fc0856"
def evaluate(url,blob,*,max_pages=30,require_text=True):
    with urllib.request.urlopen(url,timeout=25) as response:
        data=response.read(1_000_001)
    if len(data)>1_000_000 or not data.startswith(b"%PDF-"):raise ValueError("unexpected PDF")
    if hashlib.sha1(f"blob {len(data)}\0".encode()+data, usedforsecurity=False).hexdigest()!=blob:raise ValueError("source revision mismatch")
    with tempfile.TemporaryDirectory() as root:
        path=Path(root)/"fixture.pdf";path.write_bytes(data)
        n=len(PdfReader(path).pages)
        if not 1<=n<=max_pages:return {"source":url,"git_blob":blob,"status":"PAGE_BUDGET","page_count":n}
        regions=pdf_line_regions(path);lines=native_ruling_lines(path);images=native_image_regions(path)
        pages=[]
        for p in regions:
            i=p["page"];d=layout_details(p,lines[i],images[i])
            pages.append({"page":i,"status":p["status"],"regions":len(p.get("regions",[])),
                "rulings":len(lines[i]),"images":len(images[i]),"kind":d["kind"],
                "merged_cells":len((d["merged_cell_candidate"] or {}).get("cells",[])),
                "column_candidate":bool(d["reading_order_candidate"]),"caption_candidates":len(d["image_caption_candidates"])})
        assert len(pages)==n
        if require_text:assert any(p["regions"] for p in pages)
    return {"scope":"public PDF parser smoke; no human layout annotations; never automatically reorder",
         "source":url,"git_blob":blob,"sha256":hashlib.sha256(data).hexdigest(),"pages":pages,"status":"PARSED"}

def main():
    out=evaluate(URL,BLOB,max_pages=10)
    base=URL.rsplit("/",1)[0]+"/"
    out["extra_documents"]=[evaluate(base+name,blob,require_text=False) for name,blob in (
        ("federal-register-2020-17221.pdf","f2b551e882cf623035d3f15c1b3d4f2c8020d4b4"),
        ("figure_structure.pdf","2a90e125c8490a11d9df4655d968b4e3d56ce8b9"),
        ("image_structure.pdf","563b7a65efe54f0b25afb1c15c40a401ff6bbb6b"),
        ("annotations-rotated-90.pdf","fd7220d699b184e078b93053fec19fdf0e9b5357"))]
    Path("public-pdf.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
