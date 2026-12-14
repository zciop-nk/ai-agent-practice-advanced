"""Coordinate-annotated generated PDF fixtures. No external downloads, no private content."""
import json,tempfile
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import NameObject as N,DictionaryObject as D,DecodedStreamObject as Stream,NumberObject as I
from rag_quality_v4.layout import pdf_line_regions,native_ruling_lines,native_image_regions,layout_details

def fixture(path):
    w=PdfWriter()
    font=w._add_object(D({N("/Type"):N("/Font"),N("/Subtype"):N("/Type1"),N("/BaseFont"):N("/Helvetica")}))
    image=Stream()
    image.set_data(bytes([255,0,0,0,255,0,0,0,255,255,255,255]))
    image.update({N("/Type"):N("/XObject"),N("/Subtype"):N("/Image"),N("/Width"):I(2),N("/Height"):I(2),N("/ColorSpace"):N("/DeviceRGB"),N("/BitsPerComponent"):I(8)})
    img=w._add_object(image)
    def text(x,y,t):
        return f"BT /F1 10 Tf 1 0 0 1 {x} {y} Tm ({t}) Tj ET"
    def page(parts,with_image=False):
        p=w.add_blank_page(400,400)
        res=D({N("/Font"):D({N("/F1"):font})})
        if with_image:res[N("/XObject")]=D({N("/Im1"):img})
        p[N("/Resources")]=res
        stream=Stream();stream.set_data("\n".join(parts).encode("ascii"))
        p[N("/Contents")]=w._add_object(stream)
    page(["1 w 40 100 320 200 re S","40 200 m 360 200 l S","200 100 m 200 200 l S",
          text(100,250,"Merged header"),text(65,165,"Left value"),text(230,145,"Right value")])
    page([text(40,330,"Wide heading across both text columns"),
          text(40,270,"Left first"),text(240,250,"Right first"),text(40,220,"Left second"),
          text(240,200,"Right second"),text(40,170,"Left third")])
    page(["q 100 0 0 80 60 200 cm /Im1 Do Q",text(65,180,"Figure 1 sample")],True)
    page(["q 100 0 0 80 60 200 cm /Im1 Do Q","q 100 0 0 80 65 205 cm /Im1 Do Q",text(65,180,"Figure 2 ambiguous")],True)
    # Image-only page must not fabricate text or captions.
    page(["q 100 0 0 80 60 200 cm /Im1 Do Q"],True)
    with path.open("wb") as f:w.write(f)

def iou(a,b):
    intersection=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union>0 else 0

def evaluate(path):
    fixture(path)
    pages=pdf_line_regions(path);lines=native_ruling_lines(path);images=native_image_regions(path)
    if not (len(pages)==5):raise AssertionError("scripts/eval_v14_pdf_gold.py:43 check failed")
    details=[layout_details(p,lines[p["page"]],images[p["page"]]) for p in pages]
    table=(details[0]["merged_cell_candidate"] or {}).get("cells",[])
    expected=[(1,1,1,2,[40,200,360,300]),(2,1,1,1,[40,100,200,200]),(2,2,1,1,[200,100,360,200])]
    table_matches=0
    for row,col,rs,cs,box in expected:
        table_matches+=int(any((c["row"],c["column"],c["rowspan"],c["colspan"])==(row,col,rs,cs) and iou(c["bbox_pdf"],box)>=.99 for c in table))
    # Candidate reading order compared to known text order; parser omissions count as misses.
    expected_order=["Wide heading across both text columns","Left first","Left second","Left third","Right first","Right second"]
    got_order=[pages[1]["regions"][i]["text"].strip() for i in (details[1]["reading_order_candidate"] or {}).get("reading_order",[])]
    captions=details[2]["image_caption_candidates"]
    caption_match=any(iou(c["image_bbox_pdf"],[60,200,160,280])>=.99 and pages[2]["regions"][c["caption_region_index"]]["text"].strip()=="Figure 1 sample" for c in captions)
    result={"scope":"generated PDF with authored coordinate and text gold; not a real-world corpus",
            "table_cells_expected":3,"table_cells_matched":table_matches,"table_cells_returned":len(table),
            "reading_order_exact":got_order==expected_order,"reading_order_regions":len(got_order),
            "caption_correct":caption_match,"ambiguous_caption_rejected":not details[3]["image_caption_candidates"],
            "image_only_no_native_text":not pages[4]["regions"],
            "image_only_no_fabricated_caption":not details[4]["image_caption_candidates"],
            "native_pages_ok":sum(p["status"]=="OK" for p in pages),"promotion_allowed":False}
    return result

def main():
    with tempfile.TemporaryDirectory() as d:result=evaluate(Path(d)/"annotated.pdf")
    Path("annotated-pdf-report.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
