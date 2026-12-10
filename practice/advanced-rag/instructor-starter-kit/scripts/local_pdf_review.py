
"""로컬 PDFium 페이지 이미지와 검토 좌표. 네트워크·Pillow 의존성 없음."""
import base64
import hashlib
import json
import math
import struct
import zlib
from pathlib import Path
from scripts.pdf_engine import validate_pdf

def png_rgb(bitmap):
    if bitmap.n_channels!=3 or bitmap.mode!="RGB":raise ValueError("unexpected bitmap mode")
    w,h=bitmap.width,bitmap.height
    if not 1<=w*h<=1500000:raise ValueError("bitmap exceeds bound")
    data=bytes(bitmap.buffer)
    scan=b"".join(b"\0"+data[y*bitmap.stride:y*bitmap.stride+w*3] for y in range(h))
    def chunk(kind,body):
        return struct.pack(">I",len(body))+kind+body+struct.pack(">I",zlib.crc32(kind+body)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(scan,6))+chunk(b"IEND",b"")

def render_review(pdf,output,expected_sha256,annotations):
    import pypdfium2 as pdfium
    output=Path(output)
    if output.suffix.lower()!=".json" or output.exists():raise ValueError("new review JSON required")
    snapshot=validate_pdf(pdf)
    if hashlib.sha256(snapshot).hexdigest()!=expected_sha256:raise ValueError("original hash mismatch")
    doc=pdfium.PdfDocument(snapshot);result=[]
    try:
        selected=sorted({a["page"] for a in annotations if type(a.get("page")) is int and 1<=a["page"]<=len(doc)})[:4]
        for p in selected:
            page=doc[p-1];bitmap=None
            try:
                w,h=page.get_width(),page.get_height()
                if not all(math.isfinite(v) and v>0 for v in (w,h)):continue
                scale=min(1.5,math.sqrt(1400000/(w*h)))
                bitmap=page.render(scale=scale,rev_byteorder=True,force_bitmap_format=pdfium.raw.FPDFBitmap_BGR,may_draw_forms=False)
                convert=bitmap.get_posconv(page);marks=[]
                for item in annotations:
                    if item.get("page")!=p or not isinstance(item.get("excerpt"),str) or not 1<=len(item["excerpt"])<=700:continue
                    for box in item.get("boxes",[]):
                        if len(box)!=4 or not all(type(v) in (int,float) and math.isfinite(v) for v in box):continue
                        l,b,r,t=box
                        if l>=r or b>=t:continue
                        points=[convert.to_bitmap(x,y) for x,y in ((l,b),(l,t),(r,b),(r,t))]
                        x1,y1,x2,y2=min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points)
                        if 0<=x1<x2<=bitmap.width and 0<=y1<y2<=bitmap.height:
                            marks.append({"rect":[x1,y1,x2,y2],"excerpt":item["excerpt"]})
                if marks:
                    png=png_rgb(bitmap)
                    result.append({"page":p,"width":bitmap.width,"height":bitmap.height,
                                   "png_base64":base64.b64encode(png).decode("ascii"),"marks":marks[:64]})
            finally:
                if bitmap is not None:bitmap.close()
                page.close()
    finally:doc.close()
    if not result:return 0
    data=json.dumps({"schema":"pdf-review-v1","original_sha256":expected_sha256,"pages":result},ensure_ascii=False,separators=(",",":"))
    if len(data.encode("utf-8"))>12*1024*1024:raise ValueError("review JSON exceeds bound")
    with output.open("x",encoding="utf-8") as stream:stream.write(data)
    return len(result)
