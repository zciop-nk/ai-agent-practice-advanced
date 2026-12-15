"""Pinned actual public PDF inspection with independent upstream cell label and visual review images."""
import json,tempfile
from scripts.public_pdf_source import fetch_public_pdf
from pathlib import Path
import pypdfium2 as pdfium
from rag_quality_v4.layout import pdf_line_regions,native_ruling_lines,native_image_regions,layout_details
from scripts.eval_v8_pdf_public import URL,BLOB

def evaluate(root):
    out={}
    for name,blob in (("table-curves-example.pdf",BLOB),("figure_structure.pdf","2a90e125c8490a11d9df4655d968b4e3d56ce8b9"),("image_structure.pdf","563b7a65efe54f0b25afb1c15c40a401ff6bbb6b"),
                      ("federal-register-2020-17221.pdf","f2b551e882cf623035d3f15c1b3d4f2c8020d4b4"),
                      ("annotations-rotated-90.pdf","fd7220d699b184e078b93053fec19fdf0e9b5357")):
        data=fetch_public_pdf(URL.rsplit("/",1)[0]+"/"+name,blob)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/name;path.write_bytes(data)
            pages=pdf_line_regions(path);rulings=native_ruling_lines(path);images=native_image_regions(path)
            with pdfium.PdfDocument(path) as doc:
                page=doc[0]
                try:
                    bitmap=page.render(scale=1.7)
                    try:bitmap.to_pil().save(root/(name+".png"))
                    finally:bitmap.close()
                finally:page.close()
            from scripts.pdf_table_review import review_tables,upstream_label_match
            alternate=review_tables(path)
            p=pages[0];d=layout_details(p,rulings[1],images[1])
            cells=(d["merged_cell_candidate"] or {}).get("cells",[])
            cell_text=[{"row":c["row"],"column":c["column"],"bbox":c["bbox_pdf"],"text":" ".join(p["regions"][i]["text"] for i in c["region_indices"])} for c in cells]
            captions=[{"image_bbox":c["image_bbox_pdf"],"caption":p["regions"][c["caption_region_index"]]["text"],"caption_bbox":p["regions"][c["caption_region_index"]]["bbox_pdf"]} for c in d["image_caption_candidates"]]
            from scripts.pdf_figure_review import review_document
            figure_pages=review_document(path,pages)
            vector_figures=figure_pages[0]["figures"]
            from scripts.pdf_visual_labels import visual_labels,quarantine,candidate_counts
            with pdfium.PdfDocument(path) as doc:
                pg=doc[0]
                try:height=pg.get_height()
                finally:pg.close()
            # Never label incompatible page coordinates as verified table candidates.
            for fig_page in figure_pages:
                if fig_page["status"]=="REVIEW_ONLY":
                    alternate=quarantine(alternate,fig_page["figures"],fig_page["height"],page_number=fig_page["page"])
            page_reports=[]
            for native in pages:
                i=native["page"];detail=layout_details(native,rulings[i],images[i])
                page_reports.append({"page":i,"status":native["status"],"images":len(images[i]),
                    "caption_candidates":len(detail["image_caption_candidates"]),
                    "figure_review":figure_pages[i-1]["status"],"vector_figures":len(figure_pages[i-1]["figures"])})
            manual_cells=visual_labels(alternate) if name=="table-curves-example.pdf" else None
            out[name]={"blob":blob,"regions":p["regions"],"images":images[1],"cells":cell_text,"captions":captions,"vector_figure_candidates":vector_figures,
                       "page_reviews":page_reports,"manual_cells":manual_cells,"chart_conflicts":sum(t.get("classification")=="CHART_CONFLICT_REVIEW" for x in alternate if x["page"]==1 for t in x["tables"]),"manual_chart_label_match":any(v["caption_text"]=="Figure 1: Chart" and v["bar_count"]>=6 for v in vector_figures) if name=="figure_structure.pdf" else None,
                       "alternate_review":alternate,"table_candidate_counts":candidate_counts(alternate),"alternate_table_count":sum(len(x["tables"]) for x in alternate),
                       "alternate_cell_count":sum(len(t["cells"]) for x in alternate for t in x["tables"])}
            if name=="table-curves-example.pdf":
                out[name]["alternate_upstream_label_match"]=upstream_label_match(alternate)
            if name=="table-curves-example.pdf":
                # Independent pdfplumber pinned test_table.py test_table_curves: t[-2][-2] == "Uncommon".
                nr=max((c["row"] for c in cell_text),default=0);nc=max((c["column"] for c in cell_text),default=0)
                out[name]["upstream_cell_label_match"]=any(c["row"]==nr-1 and c["column"]==nc-1 and c["text"].strip()=="Uncommon" for c in cell_text)
    report={"scope":"actual pinned public PDFs; one independent upstream table label; captions require visual annotation; no automatic promotion","documents":out}
    (root/"public-layout-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:{"cells":len(v["cells"]),"captions":len(v["captions"]),"images":len(v["images"]),"upstream_cell_label_match":v.get("upstream_cell_label_match"),"vector_figures":len(v["vector_figure_candidates"]),"manual_chart_label_match":v["manual_chart_label_match"],"manual_cells":({k:x for k,x in v["manual_cells"].items() if k!="items"} if v["manual_cells"] else None),"page_reviews":v["page_reviews"],"chart_conflicts":v["chart_conflicts"],"table_candidate_counts":v["table_candidate_counts"],"alternate_table_count":v["alternate_table_count"],"alternate_cell_count":v["alternate_cell_count"],"alternate_upstream_label_match":v.get("alternate_upstream_label_match")} for k,v in out.items()}))
if __name__=="__main__":
    root=Path("v22-public-layout");root.mkdir(exist_ok=False);evaluate(root)
