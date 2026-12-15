"""Fresh public MRC positive-context retrieval A/B, fixed cross-encoder candidate, no promotion."""
import hashlib
from statistics import mean,median
from time import perf_counter
from scripts.eval_v8_public import sample,answer_texts
from scripts.eval_v16_policy_grid import retrieve
from scripts.pdf_quality import chunk_pages
from agentic.retrieval import LocalHashEmbeddings,LocalSearchBackend

def evaluate(rows,scorer):
    used={r["guid"] for r in sample(rows,"is_impossible",84,[False,True])}
    chosen=sample([r for r in rows if r["guid"] not in used],"is_impossible",24,[False])
    docs={};cases=[]
    for row in chosen:
        key=hashlib.sha256(row["context"].encode()).hexdigest()
        if key not in docs:docs[key]=chunk_pages([(1,row["context"])],key,key,size=1000,step=800)
        cases.append((row,key))
    emb=LocalHashEmbeddings();backend=LocalSearchBackend([x for group in docs.values() for x in group],emb)
    outcomes={"hybrid_k4":[],"hybrid_cross_k4":[],"hybrid_cross_k2":[]}
    # Alternate order per case; warmup separately for every policy, no provider calls.
    policies=[("hybrid_k4",4,None),("hybrid_cross_k4",4,scorer),("hybrid_cross_k2",2,scorer)]
    for i,(row,key) in enumerate(cases):
        q=row["question"];gold=[x for x in answer_texts(row) if x.strip()]
        ordered=policies if i%2==0 else policies[::-1]
        for name,k,rank in ordered:
            retrieve(backend,emb,q,"hybrid",k,reranker=rank)
            times=[]
            for _ in range(3):
                t=perf_counter()
                hits,_,_=retrieve(backend,emb,q,"hybrid",k,reranker=rank)
                times.append((perf_counter()-t)*1000)
            outcomes[name].append({"case":row["guid"],"hit":any(a in h["content"] for h in hits if h["source"]==key for a in gold),
                                   "chars":sum(len(h["content"]) for h in hits),"ms":median(times)})
    report={name:{"gold_span_hit_rate":mean(x["hit"] for x in items),"mean_chars":mean(x["chars"] for x in items),
                  "mean_case_median_ms":mean(x["ms"] for x in items),"items":items} for name,items in outcomes.items()}
    base=report["hybrid_k4"]
    for k,v in report.items():
        v["lost_baseline_hits"]=sum(a["hit"] and not b["hit"] for a,b in zip(base["items"],v["items"]))
    return {"scope":"24 fresh positive KLUE MRC cases, local hash/BM25 plus fixed public cross-encoder; retrieval only","excluded_prior":168,
            "repeats":3,"warmup":1,"policies":report,"promotion_allowed":False}
