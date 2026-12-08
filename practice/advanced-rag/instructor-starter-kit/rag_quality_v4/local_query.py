"""Approved local PDF query: same quality gate and improved chunking, no network."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from .chunking import build_chunks, STRATEGIES
from .runtime import query

def main(argv=None):
    from scripts.pdf_engine import validate_pdf
    from scripts.pdf_parsers import select_parser
    from scripts.pdf_quality import Thresholds, gate_decision
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",type=Path,required=True)
    p.add_argument("--question",required=True)
    p.add_argument("--chunking",choices=STRATEGIES,default="boundary")
    p.add_argument("--size",type=int,default=400)
    p.add_argument("--overlap",type=int,default=80)
    p.add_argument("--strategy",choices=["baseline","hybrid"],default="hybrid")
    a=p.parse_args(argv)
    if not 0<=a.overlap<a.size<=4000:
        p.error("require 0 <= overlap < size <= 4000")
    digest=hashlib.sha256(validate_pdf(a.pdf)).hexdigest()
    s=select_parser(a.pdf,"auto","ko",Thresholds())
    if not s.chosen or s.chosen.status!="PASS":
        print("BLOCKED: document quality is not PASS");return 1
    rows,parents=build_chunks([(x.page,x.text) for x in s.chosen.result.pages],digest,a.pdf.name,size=a.size,overlap=a.overlap,strategy=a.chunking)
    if not gate_decision(s.chosen.status,rows,"ko").allowed or (parents and not gate_decision(s.chosen.status,list(parents.values()),"ko").allowed):
        print("BLOCKED: chunk quality is not PASS");return 1
    # Local only: PDF contents are not committed or sent to any provider.
    out=query(a.question,rows,parents=parents,strategy=a.strategy)
    out["document_processing"]={"sha256":digest,"parser":s.chosen.parser,"chunking":a.chunking,"size":a.size,"overlap":a.overlap,"chunks":len(rows),"parents":len(parents),"layout_notes":[f"p{x.page}:{n}" for x in s.chosen.result.pages for n in x.notes]}
    print(json.dumps(out,ensure_ascii=False,indent=2))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
