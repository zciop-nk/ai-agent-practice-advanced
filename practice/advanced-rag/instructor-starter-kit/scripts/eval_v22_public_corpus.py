"""Public held-out corpus, no paid model. Separate retrieval and oracle-context recovery metrics."""
import hashlib,json,os
from pathlib import Path
from statistics import mean,median
from time import perf_counter
from scripts.eval_v8_public import DATA_REV,sample,answer_texts
from scripts.eval_v16_policy_grid import retrieve
from scripts.extractive_recovery import recover
from scripts.answer_guard import CITE
from scripts.pdf_quality import chunk_pages
from agentic.retrieval import LocalHashEmbeddings,LocalSearchBackend

def evaluate(rows):
    # Exclude first 60 per class (prior MRC calibration, heldout and span agreement).
    prior=sample(rows,"is_impossible",60,[False,True])
    used={r["guid"] for r in prior}
    chosen=sample([r for r in rows if r["guid"] not in used],"is_impossible",24,[False,True])
    if not (len(chosen)==48 and not used.intersection(r["guid"] for r in chosen)):raise AssertionError("scripts/eval_v22_public_corpus.py:18 check failed")
    docs={};entries=[]
    for row in chosen:
        d=hashlib.sha256(row["context"].encode()).hexdigest()
        if d not in docs:docs[d]=chunk_pages([(1,row["context"])],d,d,size=1000,step=800)
        entries.append((row,d))
    pool=[x for group in docs.values() for x in group]
    emb=LocalHashEmbeddings();backend=LocalSearchBackend(pool,emb)
    policies={}
    for mode in ("vector","keyword","hybrid","adaptive"):
        for k in (2,4,8):
            values=[]
            for row,d in entries:
                if row["is_impossible"]:continue # unanswerable relative to oracle context, not global corpus
                q=row["question"];gold=[x for x in answer_texts(row) if x.strip()]
                retrieve(backend,emb,q,mode,k,False) # warmup
                times=[]
                for _ in range(3):
                    t=perf_counter();selected,_,_=retrieve(backend,emb,q,mode,k,False)
                    times.append((perf_counter()-t)*1000)
                exact=any(a in x["content"] for x in selected if x["source"]==d for a in gold)
                values.append({"source_hit":any(x["source"]==d for x in selected),"gold_span_hit":exact,
                               "context_chars":sum(len(x["content"]) for x in selected),"median_ms":median(times)})
            policies[f"{mode}:k{k}"]={key:mean(x[key] for x in values) for key in values[0]}
    recovery=[]
    for row,d in entries:
        got=recover({"question":row["question"],"evidence":docs[d]})
        answer=CITE.sub("",got["answer"]) if got else ""
        gold=[x for x in answer_texts(row) if x.strip()]
        recovery.append({"negative":bool(row["is_impossible"]),"returned":bool(got),
                         "gold_span":bool(got and any(x in answer for x in gold))})
    pos=[x for x in recovery if not x["negative"]];neg=[x for x in recovery if x["negative"]]
    return {"scope":"48 new labeled KLUE MRC cases; global local-hash/BM25 retrieval on 24 answerable cases; oracle-context lexical PARTIAL recovery; not generated answer accuracy",
            "excluded_prior":120,"cases":48,"unique_contexts":len(docs),"chunks":len(pool),"warmup":1,"repeats":3,
            "policies":policies,"oracle_recovery":{"gold_span_rate":mean(x["gold_span"] for x in pos),"positive_return_rate":mean(x["returned"] for x in pos),"negative_return_rate":mean(x["returned"] for x in neg)},"promotion_allowed":False}

def main():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1":raise RuntimeError("explicit public CI only")
    from huggingface_hub import hf_hub_download
    import pyarrow.parquet as pq
    path=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename="mrc/validation-00000-of-00001.parquet",token=False)
    report=evaluate(pq.read_table(path).to_pylist())
    Path("v22-public-corpus.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
