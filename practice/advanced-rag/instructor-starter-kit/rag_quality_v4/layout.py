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
                for m in re.finditer(r"[^\r\n]+",text):
                    boxes=[]
                    for j in range(m.start(),m.end()):
                        if text[j].isspace():
                            continue
                        try:
                            b=tp.get_charbox(j)
                        except Exception:
                            continue
                        if b[2]>b[0] and b[3]>b[1]:
                            boxes.append(b)
                    if not boxes:
                        continue
                    bounds=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)]
                    regions.append({"raw_start":m.start(),"raw_end":m.end(),"text":m.group(),"bbox_pdf":[round(v,2) for v in bounds]})
                backtracks=sum(b["bbox_pdf"][3]-a["bbox_pdf"][3]>20 for a,b in zip(regions,regions[1:]))
                pages.append({"page":i+1,"status":"OK","page_bbox_pdf":list(page.get_bbox()),"regions":regions,"backtracks":backtracks})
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
