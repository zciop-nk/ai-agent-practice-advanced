"""Fresh real multilingual embedding retrieval comparison, no provider calls."""
import hashlib,json,os
from pathlib import Path
from statistics import mean,median
from time import perf_counter
from scripts.eval_v8_public import DATA_REV,sample,answer_texts
from scripts.eval_v16_policy_grid import retrieve
from scripts.pdf_quality import chunk_pages
from agentic.retrieval import LocalHashEmbeddings,LocalSearchBackend
MODEL={"repo":"intfloat/multilingual-e5-small","revision":"4a4cddf9cf6d77a61cc1c73f824ec2127773db85","license":"MIT"}

class E5:
    def __init__(self,path):
        import torch
        from transformers import AutoModel,AutoTokenizer
        self.torch=torch
        self.tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
        self.model=AutoModel.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_safetensors=True).eval()
    def encode(self,texts,prefix):
        result=[]
        for i in range(0,len(texts),8):
            inp=self.tokenizer([prefix+x for x in texts[i:i+8]],max_length=512,padding=True,truncation=True,return_tensors="pt")
            with self.torch.inference_mode():
                h=self.model(**inp).last_hidden_state
                mask=inp["attention_mask"].unsqueeze(-1)
                v=(h*mask).sum(1)/mask.sum(1).clamp(min=1)
                v=self.torch.nn.functional.normalize(v,p=2,dim=1)
                result.extend(v.tolist())
        return result
    def embed_documents(self,texts):return self.encode(texts,"passage: ")
    def embed_query(self,text):return self.encode([text],"query: ")[0]

def evaluate(rows,semantic):
    old={r["guid"] for r in sample(rows,"is_impossible",108,[False,True])}
    chosen=sample([r for r in rows if r["guid"] not in old],"is_impossible",24,[False])
    docs={};cases=[]
    for row in chosen:
        key=hashlib.sha256(row["context"].encode()).hexdigest()
        if key not in docs:docs[key]=chunk_pages([(1,row["context"])],key,key,size=1000,step=800)
        cases.append((row,key))
    pool=[x for g in docs.values() for x in g]
    backends={}
    for name,emb in (("hash",LocalHashEmbeddings()),("semantic",semantic)):
        t=perf_counter();backend=LocalSearchBackend(pool,emb)
        backends[name]=(backend,emb,(perf_counter()-t)*1000)
    policies=[("hash_vector_k4","hash","vector",4),("keyword_k4","hash","keyword",4),("hash_hybrid_k4","hash","hybrid",4),("semantic_vector_k4","semantic","vector",4),("semantic_hybrid_k4","semantic","hybrid",4),("semantic_hybrid_k2","semantic","hybrid",2)]
    out={name:[] for name,*_ in policies}
    for i,(row,key) in enumerate(cases):
        gold=[x for x in answer_texts(row) if x.strip()]
        for name,kind,mode,k in (policies if i%2==0 else policies[::-1]):
            b,e,_=backends[kind]
            retrieve(b,e,row["question"],mode,k)
            times=[]
            for _ in range(3):
                t=perf_counter();hits,_,_=retrieve(b,e,row["question"],mode,k);times.append((perf_counter()-t)*1000)
            out[name].append({"case":row["guid"],"hit":any(a in x["content"] for x in hits if x["source"]==key for a in gold),
                              "chars":sum(len(x["content"]) for x in hits),"ms":median(times)})
    report={n:{"gold_span_hit_rate":mean(x["hit"] for x in items),"mean_context_chars":mean(x["chars"] for x in items),
               "mean_case_median_ms":mean(x["ms"] for x in items),"items":items} for n,items in out.items()}
    base=report["hash_hybrid_k4"]["items"]
    for v in report.values():v["lost_baseline_hits"]=sum(a["hit"] and not b["hit"] for a,b in zip(base,v["items"]))
    return {"scope":"24 new answerable KLUE cases, public dense model, fixed existing heuristic gate; not OpenAI or industrial safety answer accuracy",
            "model":MODEL,"excluded_prior":216,"chunks":len(pool),"warmup":1,"repeats":3,
            "index_build_ms":{k:v[2] for k,v in backends.items()},"policies":report,"promotion_allowed":False}
def document_holdout(rows, *, positive=48, negative=24, prior_per_class=132, exclude_contexts=()):
    """Disjoint GUIDs AND normalized original contexts, one case per context."""
    def key(row):
        return hashlib.sha256(" ".join(row["context"].split()).encode()).hexdigest()
    prior=sample(rows,"is_impossible",prior_per_class,[False,True])
    used={key(r) for r in prior}|{key(r) for r in exclude_contexts}
    selected=[]
    for label,count in ((False,positive),(True,negative)):
        if count==0:continue
        eligible=sorted((r for r in rows if r["is_impossible"]==label),
                        key=lambda r:hashlib.sha256(r["guid"].encode()).digest())
        found=0
        for row in eligible:
            digest=key(row)
            if digest in used:continue
            used.add(digest)
            selected.append(row)
            found+=1
            if found==count:break
        if found!=count:raise ValueError("insufficient distinct public contexts")
    return selected

def evaluate_document_holdout(rows,semantic):
    """New document-level held-out set; no tuning or automatic promotion."""
    from rag_quality_v4.review_candidates import review_window
    from scripts.extractive_recovery import recover
    chosen=document_holdout(rows)
    docs={};cases=[]
    for row in chosen:
        key=hashlib.sha256(row["context"].encode()).hexdigest()
        docs[key]=chunk_pages([(1,row["context"])],key,key,size=1000,step=800)
        cases.append((row,key))
    pool=[x for group in docs.values() for x in group]
    emb=LocalHashEmbeddings()
    backends={"hash":(LocalSearchBackend(pool,emb),emb),
              "semantic":(LocalSearchBackend(pool,semantic),semantic)}
    policies=[("hash_hybrid_k4","hash","hybrid",4),
              ("semantic_vector_k4","semantic","vector",4),
              ("semantic_hybrid_k4","semantic","hybrid",4),
              ("semantic_hybrid_k2","semantic","hybrid",2)]
    outcomes={name:[] for name,*_ in policies}
    recovery=[]
    adaptive_items=[];gap_items=[];budget_items={}
    from scripts.adaptive_context_review import reduce_context,vector_gap_review
    from scripts.public_context_budget import measure
    # Existing pinned runtime tokenizer; public CI only, not provider billing.
    import tiktoken
    enc=tiktoken.get_encoding("o200k_base")
    count=lambda text:len(enc.encode(text,disallowed_special=()))
    for i,(row,key) in enumerate(cases):
        q=row["question"];gold=[x for x in answer_texts(row) if x.strip()]
        negative=bool(row["is_impossible"])
        if not negative:
            for name,kind,mode,k in (policies if i%2==0 else policies[::-1]):
                backend,encoder=backends[kind]
                retrieve(backend,encoder,q,mode,k)
                times=[]
                for _ in range(3):
                    start=perf_counter()
                    hits,_,_=retrieve(backend,encoder,q,mode,k)
                    times.append((perf_counter()-start)*1000)
                ranks=[j for j,h in enumerate(hits,1) if h["source"]==key
                       and any(a in h["content"] for a in gold)]
                outcomes[name].append({"case":row["guid"],"hit":bool(ranks),
                    "reciprocal_rank":1/min(ranks) if ranks else 0.0,
                    "chars":sum(len(h["content"]) for h in hits),"ms":median(times)})
                if name.startswith("semantic_"):
                    for wire,value in measure(q,hits,key,gold,count).items():
                        budget_items.setdefault(name+":"+wire,[]).append(value)
                if name=="semantic_vector_k4":
                    reduced,reason=vector_gap_review(q,hits)
                    gap_items.append({"case":row["guid"],"reason":reason,"baseline_hit":bool(ranks),
                        "hit":any(h["source"]==key and any(a in h["content"] for a in gold) for h in reduced),
                        "baseline_chars":sum(len(h["content"]) for h in hits),"chars":sum(len(h["content"]) for h in reduced)})
                if name=="semantic_hybrid_k4":
                    start=perf_counter()
                    reduced,reason=reduce_context(q,hits)
                    elapsed=(perf_counter()-start)*1000
                    retained=any(h["source"]==key and any(a in h["content"] for a in gold) for h in reduced)
                    adaptive_items.append({"case":row["guid"],"reason":reason,
                        "baseline_hit":bool(ranks),"hit":retained,"k":len(reduced),
                        "baseline_chars":sum(len(h["content"]) for h in hits),
                        "chars":sum(len(h["content"]) for h in reduced),"added_ms":elapsed})
        # Negative labels apply only to their original context, never global retrieval.
        for name,got in (("strict_partial",recover({"question":q,"evidence":docs[key]})),
                         ("review_only",review_window(q,docs[key]))):
            from scripts.answer_guard import CITE
            answer=(got.get("excerpt") or CITE.sub("",got.get("answer",""))) if got else ""
            recovery.append({"case":row["guid"],"policy":name,"negative":negative,
                "returned":bool(got),"gold_span":not negative and any(a in answer for a in gold)})
    baseline=outcomes["hash_hybrid_k4"]
    result={name:{"gold_span_hit_rate":mean(x["hit"] for x in items),
        "mrr":mean(x["reciprocal_rank"] for x in items),
        "mean_context_chars":mean(x["chars"] for x in items),
        "mean_case_median_ms":mean(x["ms"] for x in items),
        "lost_baseline_hits":sum(a["hit"] and not b["hit"] for a,b in zip(baseline,items)),
        "items":items} for name,items in outcomes.items()}
    oracle={}
    for name in ("strict_partial","review_only"):
        pos=[x for x in recovery if x["policy"]==name and not x["negative"]]
        neg=[x for x in recovery if x["policy"]==name and x["negative"]]
        oracle[name]={"positive_return_rate":mean(x["returned"] for x in pos),
            "positive_gold_span_rate":mean(x["gold_span"] for x in pos),
            "negative_return_rate":mean(x["returned"] for x in neg)}
    return {"scope":"document-disjoint KLUE contexts; review-only excerpts are not answers",
        "positive_cases":48,"negative_oracle_cases":24,"prior_guid_exclusion":264,
        "unique_contexts":len(docs),"chunks":len(pool),"policies":result,
        "oracle_recovery":oracle,
        "public_serialized_budget":{"encoding":"o200k_base","reserve":96,"min_output":96,
            "scope":"actual public retrieved context, serialized input/schema only, no generated output or billed tokens",
            "policies":{name:{"cases":len(items),"mean_input_and_schema_tokens":mean(x["input_and_schema_tokens"] for x in items),
                "estimated_fit_rate":mean(x["estimated_fit"] for x in items),
                "gold_retained_rate":mean(x["gold_retained"] for x in items),
                "fit_and_gold_rate":mean(x["fit_and_gold"] for x in items)} for name,items in budget_items.items()}},
        "vector_gap_review":{"cases":len(gap_items),"hit_rate":mean(x["hit"] for x in gap_items),
            "lost_baseline_hits":sum(x["baseline_hit"] and not x["hit"] for x in gap_items),
            "mean_chars":mean(x["chars"] for x in gap_items),"mean_baseline_chars":mean(x["baseline_chars"] for x in gap_items),
            "reduced_cases":sum(x["chars"]<x["baseline_chars"] for x in gap_items),"promotion_allowed":False,"items":gap_items},
        "adaptive_context_review":{"cases":len(adaptive_items),"hit_rate":mean(x["hit"] for x in adaptive_items),
            "lost_baseline_hits":sum(x["baseline_hit"] and not x["hit"] for x in adaptive_items),
            "mean_chars":mean(x["chars"] for x in adaptive_items),
            "mean_baseline_chars":mean(x["baseline_chars"] for x in adaptive_items),
            "mean_added_ms":mean(x["added_ms"] for x in adaptive_items),
            "reduced_cases":sum(x["chars"]<x["baseline_chars"] for x in adaptive_items),
            "promotion_allowed":False,"items":adaptive_items},"promotion_allowed":False}

def main():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1":raise RuntimeError("public CI only")
    import torch
    from huggingface_hub import hf_hub_download,snapshot_download
    import pyarrow.parquet as pq
    torch.set_num_threads(2)
    data=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename="mrc/validation-00000-of-00001.parquet",token=False)
    path=snapshot_download(repo_id=MODEL["repo"],revision=MODEL["revision"],allow_patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","sentencepiece.bpe.model","spm.model","model.safetensors","added_tokens.json"],token=False)
    os.environ["HF_HUB_OFFLINE"]="1"
    rows=pq.read_table(data).to_pylist()
    semantic=E5(path)
    result=evaluate(rows,semantic)
    result["document_holdout"]=evaluate_document_holdout(rows,semantic)
    from scripts.eval_v31_small_chunks import evaluate_small_chunks
    result["fresh_small_chunks"]=evaluate_small_chunks(rows,semantic)
    with Path("v25-dense-comparison.json").open("x",encoding="utf-8") as f:json.dump(result,f,indent=2)
    print(json.dumps({**result,"policies":{k:{a:b for a,b in v.items() if a!="items"} for k,v in result["policies"].items()}},indent=2))
if __name__=="__main__":main()
