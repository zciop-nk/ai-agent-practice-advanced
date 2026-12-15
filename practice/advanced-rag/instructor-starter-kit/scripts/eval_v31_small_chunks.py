"""Fresh exact-context-disjoint public retrieval + prompt-budget comparison."""
import hashlib
from statistics import mean,median
from time import perf_counter
from scripts.eval_v25_dense import document_holdout
from scripts.eval_v8_public import answer_texts
from scripts.eval_v16_policy_grid import retrieve
from scripts.pdf_quality import chunk_pages
from rag_quality_v4.chunking import build_chunks
from agentic.retrieval import LocalSearchBackend
from scripts.public_context_budget import measure

def evaluate_small_chunks(rows,semantic):
    import tiktoken
    enc=tiktoken.get_encoding("o200k_base")
    count=lambda t:len(enc.encode(t,disallowed_special=()))
    previous=document_holdout(rows)
    cases=document_holdout(rows,positive=48,negative=0,exclude_contexts=previous)
    configs=[("fixed1000",1000,200),("boundary360",360,100),("boundary220",220,60)]
    result={};paired={}
    for name,size,overlap in configs:
        corpus=[];questions=[]
        for row in cases:
            context=row["context"];source=hashlib.sha256(context.encode()).hexdigest()
            if name=="fixed1000":chunks=chunk_pages([(1,context)],source,source,size=size,step=size-overlap)
            else:chunks,_=build_chunks([(1,context)],source,source,size=size,overlap=overlap,strategy="boundary")
            corpus.extend(chunks)
            questions.append((row,source))
        start=perf_counter();backend=LocalSearchBackend(corpus,semantic);build_ms=(perf_counter()-start)*1000
        for k in (2,4):
            items=[]
            for row,source in questions:
                q=row["question"];gold=[x for x in answer_texts(row) if x.strip()]
                retrieve(backend,semantic,q,"hybrid",k)
                times=[]
                for _ in range(3):
                    start=perf_counter();hits,_,_=retrieve(backend,semantic,q,"hybrid",k);times.append((perf_counter()-start)*1000)
                wire=measure(q,hits,source,gold,count)["packed"]
                items.append({"case":row["guid"],"hit":wire["gold_retained"],"fit":wire["estimated_fit"],
                    "fit_gold":wire["fit_and_gold"],"input_tokens":wire["input_and_schema_tokens"],
                    "chars":sum(len(r["content"]) for r in hits),"ms":median(times)})
            label=name+"_k"+str(k);paired[label]=items
            result[label]={"cases":len(items),"chunks":len(corpus),"index_ms":build_ms,
                "gold_rate":mean(x["hit"] for x in items),"estimated_fit_rate":mean(x["fit"] for x in items),
                "fit_and_gold_rate":mean(x["fit_gold"] for x in items),"mean_input_tokens":mean(x["input_tokens"] for x in items),
                "mean_context_chars":mean(x["chars"] for x in items),"mean_median_search_ms":mean(x["ms"] for x in items)}
    base=paired["fixed1000_k4"]
    for name,items in paired.items():result[name]["lost_baseline_hits"]=sum(a["hit"] and not b["hit"] for a,b in zip(base,items))
    return {"scope":"48 new positive KLUE contexts excluding prior 264 GUID contexts and v26 72 contexts; exact normalized context dedup only; no LIVE or answer generation",
        "policies":result,"promotion_allowed":False}
