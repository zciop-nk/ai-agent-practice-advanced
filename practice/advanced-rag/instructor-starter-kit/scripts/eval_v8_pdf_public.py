"""Public PDF parser smoke, not ground-truth layout accuracy. No credential or private files."""
import hashlib,json,tempfile,urllib.request
from pathlib import Path
from pypdf import PdfReader
from rag_quality_v4.layout import pdf_line_regions,native_ruling_lines,native_image_regions,layout_details

URL="https://raw.githubusercontent.com/jsvine/pdfplumber/af4c1b149d736e876197c345a6b0378d17b3d189/tests/pdfs/table-curves-example.pdf"
BLOB="3a309e81602011404e064b15817f2547a7fc0856"
def main():
    with urllib.request.urlopen(URL,timeout=25) as response:
        data=response.read(1_000_001)
    if len(data)>1_000_000 or not data.startswith(b"%PDF-"):raise ValueError("unexpected PDF")
    if hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()!=BLOB:raise ValueError("source revision mismatch")
    with tempfile.TemporaryDirectory() as root:
        path=Path(root)/"fixture.pdf";path.write_bytes(data)
        n=len(PdfReader(path).pages)
        if not 1<=n<=10:raise ValueError("page budget")
        regions=pdf_line_regions(path);lines=native_ruling_lines(path);images=native_image_regions(path)
        pages=[]
        for p in regions:
            i=p["page"];d=layout_details(p,lines[i],images[i])
            pages.append({"page":i,"status":p["status"],"regions":len(p.get("regions",[])),
                "rulings":len(lines[i]),"images":len(images[i]),"kind":d["kind"],
                "merged_cells":len((d["merged_cell_candidate"] or {}).get("cells",[])),
                "column_candidate":bool(d["reading_order_candidate"]),"caption_candidates":len(d["image_caption_candidates"])})
        assert len(pages)==n
        assert any(p["regions"] for p in pages)
    out={"scope":"public PDF parser smoke; no human layout annotations; never automatically reorder",
         "source":URL,"git_blob":BLOB,"sha256":hashlib.sha256(data).hexdigest(),"pages":pages}
    Path("public-pdf.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
