
import hashlib,json
from pypdf import PdfWriter
from scripts.local_pdf_review import render_review

def test_pdfium_local_review_renders_png_and_coordinates(tmp_path):
    pdf=tmp_path/"original.pdf"
    w=PdfWriter();w.add_blank_page(200,200);w.write(pdf)
    data=pdf.read_bytes();digest=hashlib.sha256(data).hexdigest()
    dest=tmp_path/"review.json"
    n=render_review(pdf,dest,digest,[{"page":1,"excerpt":"fixture","boxes":[[10,20,50,40]]}])
    assert n==1 and pdf.read_bytes()==data
    p=json.loads(dest.read_text(encoding="utf-8"))["pages"][0]
    assert p["png_base64"].startswith("iVBORw0KGgo")
    assert p["marks"][0]["rect"]==[15,240,75,270]
