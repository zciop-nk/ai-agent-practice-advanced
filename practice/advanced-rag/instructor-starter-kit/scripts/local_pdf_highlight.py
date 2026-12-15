
"""검증된 원본 PDF에서 유일한 근거 위치만 별도 PDF에 강조 표시한다."""
from pathlib import Path
import hashlib
from io import BytesIO
from scripts.pdf_engine import validate_pdf
import math

def write_highlights(pdf,output,expected_sha256,annotations):
    from pypdf import PdfReader,PdfWriter
    from pypdf.annotations import Highlight
    from pypdf.generic import ArrayObject,FloatObject
    pdf,output=Path(pdf),Path(output)
    if output.suffix.lower()!=".pdf" or output.exists() or pdf.resolve()==output.resolve():
        raise ValueError("new PDF output required")
    snapshot=validate_pdf(pdf)
    if hashlib.sha256(snapshot).hexdigest()!=expected_sha256:
        raise ValueError("original PDF hash mismatch")
    reader=PdfReader(BytesIO(snapshot))
    writer=PdfWriter(clone_from=reader)
    count=0
    for item in annotations:
        p=item["page"]
        if type(p) is not int or not 1<=p<=len(reader.pages):continue
        page=reader.pages[p-1]
        if page.rotation%360 or float(page.get("/UserUnit",1))!=1:continue
        crop=page.cropbox
        for box in item.get("boxes") or []:
            if len(box)!=4 or not all(type(v) in (int,float) and math.isfinite(v) for v in box):continue
            l,b,r,t=box
            if not float(crop.left)<=l<r<=float(crop.right) or not float(crop.bottom)<=b<t<=float(crop.top):continue
            quad=ArrayObject([FloatObject(v) for v in (l,t,r,t,l,b,r,b)])
            writer.add_annotation(page_number=p-1,annotation=Highlight(rect=(l,b,r,t),quad_points=quad))
            count+=1
    if not count:return 0
    # Serialize before opening destination; failed serialization cannot leave a partial PDF.
    buffer=BytesIO()
    writer.write(buffer)
    with output.open("xb") as stream:
        try:stream.write(buffer.getvalue())
        except Exception:
            stream.close()
            output.unlink(missing_ok=True)
            raise
    return count
