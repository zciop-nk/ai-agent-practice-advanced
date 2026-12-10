"""Offline retrieval policy sweep; results never change production settings."""
from __future__ import annotations
import argparse,json,statistics
from pathlib import Path
from .quality_eval import CASES
from .runtime import fixture_rows,query

POLICIES=[
 {"k":4,"min_similarity":0.22,"min_coverage":0.5},
 {"k":2,"min_similarity":0.22,"min_coverage":0.5},
 {"k":4,"min_similarity":0.35,"min_coverage":0.6},
 {"k":4,"min_similarity":0.45,"min_coverage":0.75},
 {"k":6,"min_similarity":0.22,"min_coverage":0.5},
]

def evaluate():
 rows=fixture_rows()
 results=[]
 for policy in POLICIES:
  cases=[]
  for cid,q,gold in CASES:
   r=query(q,rows,retrieval_policy=policy)
   u=r["usage"]
   cases.append({"case":cid,"expected":gold,"actual":r["decision"],"matched":r["decision"]==gold,
      "context_chars":u["context_chars"],"elapsed_ms":u["elapsed_ms"],
      "selected_candidates":sum(sum(x["selected"] for x in d["ranked"]) for d in r["diagnostics"]),
      "external_calls":sum(u[k] for k in ("embedding_calls","llm_calls","db_calls"))})
  results.append({"policy":policy,"correct":sum(c["matched"] for c in cases),"total":len(cases),
      "unsafe_acceptances":sum(c["expected"]=="ABSTAIN" and c["actual"]!="ABSTAIN" for c in cases),
      "mean_context_chars":round(statistics.mean(c["context_chars"] for c in cases),1),
      "median_ms":round(statistics.median(c["elapsed_ms"] for c in cases),2),
      "external_calls":sum(c["external_calls"] for c in cases),"cases":cases})
 # Rank by abstention failures, correct decisions, then context size. Never auto-promote.
 best=min(results,key=lambda r:(r["unsafe_acceptances"],-r["correct"],r["mean_context_chars"]))
 return {"scope":"same synthetic development cases; not a held-out benchmark or semantic accuracy",
         "default_unchanged":True,"candidate":best["policy"],"results":results}

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument("--report",type=Path)
 a=p.parse_args(argv)
 if a.report and (a.report.exists() or a.report.suffix.lower()!=".json"):p.error("report must be a new JSON file")
 r=evaluate();s=json.dumps(r,ensure_ascii=False,indent=2)
 if a.report:
  with a.report.open("x",encoding="utf-8") as f:f.write(s+"\n")
 print(s)
 return int(any(x["external_calls"] for x in r["results"]))
if __name__=="__main__":raise SystemExit(main())
