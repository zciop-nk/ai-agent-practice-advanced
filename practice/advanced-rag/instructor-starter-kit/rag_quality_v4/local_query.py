"""Approved local PDF query: same quality gate and improved chunking, no network."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from .chunking import build_chunks, STRATEGIES
from .runtime import query
from .layout import repair_dropcaps, pdf_line_regions, matched_region, review_geometry, matched_excerpt_regions, native_ruling_lines, classify_layout_candidate

def main(argv=None):
    from scripts.pdf_engine import validate_pdf
    from scripts.pdf_parsers import select_parser
    from scripts.pdf_quality import Thresholds, gate_decision, evaluate_document
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",type=Path,required=True)
    p.add_argument("--question",required=True)
    p.add_argument("--chunking",choices=STRATEGIES,default="boundary")
    p.add_argument("--size",type=int,default=400)
    p.add_argument("--overlap",type=int,default=80)
    p.add_argument("--strategy",choices=["baseline","hybrid"],default="hybrid")
    p.add_argument("--repair-layout",action="store_true",help="apply only unique geometry-confirmed split-cap repairs")
    p.add_argument("--layout-regions",action="store_true",help="local PDFium line coordinate diagnostics")
    p.add_argument("--highlight-output",type=Path,help="새 로컬 PDF에 검증된 원문 위치만 강조")
    p.add_argument("--review-output",type=Path,help="브라우저에서 로컬 확인할 페이지 이미지와 좌표 JSON")
    a=p.parse_args(argv)
    if a.highlight_output and (not a.layout_regions or a.highlight_output.exists() or a.highlight_output.suffix.lower()!=".pdf"):
        p.error("--layout-regions 및 새 PDF 출력 경로가 필요합니다")
    if a.review_output and (not a.layout_regions or a.review_output.exists() or a.review_output.suffix.lower()!=".json"):
        p.error("--layout-regions 및 새 JSON 출력 경로가 필요합니다")
    if not 0<=a.overlap<a.size<=4000:
        p.error("require 0 <= overlap < size <= 4000")
    # Every parser/geometry/render operation uses the same validated private snapshot.
    import tempfile
    original=a.pdf
    snapshot=validate_pdf(original)
    digest=hashlib.sha256(snapshot).hexdigest()
    with tempfile.TemporaryDirectory(prefix="pdf-review-") as tmp:
        a.pdf=Path(tmp)/original.name
        a.pdf.write_bytes(snapshot)
        return _run(a,digest,select_parser,Thresholds,gate_decision,evaluate_document)

def _run(a,digest,select_parser,Thresholds,gate_decision,evaluate_document):
    s=select_parser(a.pdf,"auto","ko",Thresholds())
    if not s.chosen or s.chosen.status!="PASS":
        print("BLOCKED: document quality is not PASS");return 1
    pages=[]; edits=[]
    for x in s.chosen.result.pages:
        text, changes=repair_dropcaps(x.text,x.notes) if a.repair_layout else (x.text,[])
        pages.append((x.page,text,x.has_images))
        edits.extend({"page":x.page,**e} for e in changes)
    if evaluate_document(pages,"ko",Thresholds()).status!="PASS":
        print("BLOCKED: repaired document quality is not PASS");return 1
    prefix=digest+"-repaired" if edits else digest
    rows,parents=build_chunks([(i,t) for i,t,_ in pages],prefix,a.pdf.name,size=a.size,overlap=a.overlap,strategy=a.chunking)
    if not gate_decision(s.chosen.status,rows,"ko").allowed or (parents and not gate_decision(s.chosen.status,list(parents.values()),"ko").allowed):
        print("BLOCKED: chunk quality is not PASS");return 1
    # Local only: PDF contents are not committed or sent to any provider.
    out=query(a.question,rows,parents=parents,strategy=a.strategy)
    out["document_processing"]={"sha256":digest,"parser":s.chosen.parser,"chunking":a.chunking,"size":a.size,"overlap":a.overlap,"chunks":len(rows),"parents":len(parents),"layout_notes":[f"p{x.page}:{n}" for x in s.chosen.result.pages for n in x.notes]}
    out["document_processing"]["dropcap_repairs"]=edits
    if a.layout_regions:
        try:
            geometry=pdf_line_regions(a.pdf)
        except (ImportError,RuntimeError,OSError,ValueError) as exc:
            out["document_processing"]["geometry_status"]="UNAVAILABLE:"+type(exc).__name__
            if a.highlight_output:out["document_processing"]["highlight_status"]="GEOMETRY_UNAVAILABLE"
            if a.review_output:out["document_processing"]["review_status"]="GEOMETRY_UNAVAILABLE"
        else:
            try:
                rulings=native_ruling_lines(a.pdf)
                ruling_status="EXTRACTED"
            except Exception as exc:
                rulings={}
                ruling_status="UNAVAILABLE:"+type(exc).__name__
            out["document_processing"]["ruling_status"]=ruling_status
            from .layout import native_image_regions,layout_details
            try:
                images=native_image_regions(a.pdf)
                out["document_processing"]["image_geometry_status"]="EXTRACTED"
            except Exception as exc:
                images={}
                out["document_processing"]["image_geometry_status"]="UNAVAILABLE:"+type(exc).__name__
            out["document_processing"]["geometry"]=[{**{k:v for k,v in p.items() if k!="regions"},"line_count":len(p["regions"]),"structure_review":review_geometry(p),
                "ruling_count":len(rulings[p["page"]]) if p["page"] in rulings else None,
                "layout_candidate":classify_layout_candidate(p,ruling_lines=rulings.get(p["page"],[]))["kind"],
                "layout_details":layout_details(p,rulings.get(p["page"],[]),images.get(p["page"],[]))} for p in geometry]
            annotations=[]
            sources={r["id"]:r for r in out["sources"]}
            by_page={p["page"]:p for p in geometry}
            for task in out["tasks"]:
                source=sources.get(task.get("source_id"))
                if source and task.get("excerpt"):
                    pg=by_page.get(source["page"],{})
                    task["source_bbox_pdf"]=matched_region(task["excerpt"],pg.get("regions",[]))
                    boxes=matched_excerpt_regions(task["excerpt"],pg.get("regions",[]))
                    task["source_boxes_pdf"]=boxes
                    if boxes:annotations.append({"page":source["page"],"boxes":boxes,"excerpt":task["excerpt"]})
            if a.highlight_output:
                from scripts.local_pdf_highlight import write_highlights
                try:
                    count=write_highlights(a.pdf,a.highlight_output,digest,annotations)
                    out["document_processing"].update(highlight_count=count,highlight_status="CREATED" if count else "NO_UNIQUE_LOCATION")
                except Exception as exc:
                    out["document_processing"].update(highlight_count=0,highlight_status="FAILED:"+type(exc).__name__)
            if a.review_output:
                from scripts.local_pdf_review import render_review
                try:
                    n=render_review(a.pdf,a.review_output,digest,annotations)
                    out["document_processing"].update(review_pages=n,review_status="CREATED" if n else "NO_UNIQUE_LOCATION")
                except Exception as exc:
                    out["document_processing"].update(review_pages=0,review_status="FAILED:"+type(exc).__name__)
    print(json.dumps(out,ensure_ascii=False,indent=2))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
