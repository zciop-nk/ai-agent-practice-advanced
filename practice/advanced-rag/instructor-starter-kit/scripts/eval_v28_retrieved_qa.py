"""End-to-end public local retrieval + extractive QA evaluation.

Same document-disjoint v26 cohort for paired comparison. Fixed thresholds,
no tuning, no provider calls, no promotion. Negative labels are oracle-only.
"""
import hashlib,json,math,os
from pathlib import Path
from statistics import mean
from time import perf_counter
from scripts.eval_v25_dense import MODEL as E5_MODEL,E5,document_holdout
from scripts.eval_v14_mrc_span import MODEL as QA_MODEL,KOREAN_MODEL,load,norm
from scripts.eval_v8_public import DATA_REV,answer_texts
from scripts.eval_v16_policy_grid import retrieve
from scripts.pdf_quality import chunk_pages
from agentic.retrieval import LocalHashEmbeddings,LocalSearchBackend

def ranked_candidates(q,rows,scorer,cache,*,rank_penalty=0.0):
    if not math.isfinite(rank_penalty) or rank_penalty<0:raise ValueError("invalid rank penalty")
    choices=[]
    for rank,row in enumerate(rows,1):
        key=(q,str(row["id"]),row["content"])
        if key not in cache:cache[key]=scorer(q,row["content"])
        pred=cache[key]
        if pred is None:continue
        a,b=pred["start"],pred["end"]
        if (type(a) is not int or type(b) is not int or not 0<=a<b<=len(row["content"])
            or pred["text"]!=row["content"][a:b]
            or not math.isfinite(pred["margin"])):
            raise ValueError("invalid local QA span")
        if not norm(pred["text"]):continue
        alternatives=[]
        for alt in pred.get("alternatives",[]):
            x,y=alt["start"],alt["end"]
            if (type(x) is not int or type(y) is not int or not 0<=x<y<=len(row["content"])
                or alt["text"]!=row["content"][x:y] or not math.isfinite(alt["margin"])):
                raise ValueError("invalid QA alternative span")
            if norm(alt["text"]):alternatives.append(alt)
        choices.append({**pred,"alternatives":alternatives,"source":row["source"],"rank":rank})
    return sorted(choices,key=lambda x:(x["margin"]-rank_penalty*(x["rank"]-1),-x["rank"]),reverse=True)

def supported_candidate(primary,korean,*,policy="shortlist",threshold=0):
    """Primary model supplies answerability; Korean scores never compared to primary logits."""
    if policy not in ("shortlist","korean_gated","shortlist_fallback") or not math.isfinite(threshold):raise ValueError("invalid support policy")
    by_rank={x["rank"]:x for x in primary if x["margin"]>=threshold}
    choices=[]
    for second in korean:
        first=by_rank.get(second["rank"])
        if first is None or first["source"]!=second["source"]:continue
        if policy=="korean_gated":
            # Same chunk is not semantic validation. Keep as a separately measured hypothesis.
            return {**second,"margin":first["margin"]}
        other=second.get("alternatives") or [second]
        for i,a in enumerate(first.get("alternatives") or [first]):
            if a["margin"]<threshold:continue
            for j,b in enumerate(other):
                # Same chunk + same normalized span AND overlapping offsets.
                if norm(a["text"])!=norm(b["text"]) or max(a["start"],b["start"])>=min(a["end"],b["end"]):continue
                candidate={**a,"source":first["source"],"rank":first["rank"]}
                # Fixed rank-based bonus, not cross-model raw-logit addition.
                score=a["margin"]-2*(first["rank"]-1)+2/(1+j)+1/(1+i)
                choices.append((score,-first["rank"],-i,-j,candidate))
                break
    if choices:return max(choices,key=lambda x:x[:4])[4]
    return next((p for p in primary if p["margin"]>=threshold),None) if policy=="shortlist_fallback" else None

def best_candidate(q,rows,scorer,cache,*,rank_penalty=0.0):
    choices=ranked_candidates(q,rows,scorer,cache,rank_penalty=rank_penalty)
    return choices[0] if choices else None

def staged_candidate(q,rows,scorer,*,threshold=10):
    if not math.isfinite(threshold):raise ValueError("invalid early threshold")
    cache={}
    early=best_candidate(q,rows[:2],scorer,cache)
    if early and early["margin"]>=threshold:return early,len(cache)
    return best_candidate(q,rows,scorer,cache),len(cache)

def item(pred,gold,source,negative):
    return {"negative":negative,"margin":pred["margin"] if pred else None,
        "text_exact":bool(pred and norm(pred["text"]) in gold),
        "source_exact":bool(pred and pred["source"]==source),
        "rank":pred["rank"] if pred else None}

def summarize(items,threshold):
    pos=[x for x in items if not x["negative"]]
    neg=[x for x in items if x["negative"]]
    accepted=lambda x:x["margin"] is not None and x["margin"]>=threshold
    correct=lambda x:accepted(x) and x["text_exact"] and x["source_exact"]
    if not pos or not neg:raise ValueError("positive and negative oracle cases required")
    return {"threshold":threshold,"positive_cases":len(pos),"negative_oracle_cases":len(neg),
        "grounded_exact_match":mean(correct(x) for x in pos),
        "text_exact_match":mean(accepted(x) and x["text_exact"] for x in pos),
        "false_abstention_rate":mean(not accepted(x) for x in pos),
        "wrong_answer_rate":mean(accepted(x) and not correct(x) for x in pos),
        "negative_oracle_answer_rate":mean(accepted(x) for x in neg)}

def evaluate(rows,semantic,scorer,*,token_counter=None,second_scorer=None):
    chosen=document_holdout(rows)
    docs={};cases=[]
    for r in chosen:
        source=hashlib.sha256(r["context"].encode()).hexdigest()
        docs[source]=chunk_pages([(1,r["context"])],source,source,size=1000,step=800)
        cases.append((r,source))
    pool=[x for g in docs.values() for x in g]
    hash_emb=LocalHashEmbeddings()
    backends={"hash":(LocalSearchBackend(pool,hash_emb),hash_emb),
              "semantic":(LocalSearchBackend(pool,semantic),semantic)}
    policies={"hash_hybrid_k4":("hash","hybrid",4),"semantic_vector_k4":("semantic","vector",4),
              "semantic_hybrid_k4":("semantic","hybrid",4),"semantic_hybrid_k2":("semantic","hybrid",2)}
    variants=("semantic_hybrid_rank_prior","semantic_hybrid_early_stop")
    out={n:[] for n in (*policies,*variants,"oracle_chunked")}
    times=[];calls=0;early_work=[];window_items=[]
    from scripts.context_window_review import qa_window,sentence_windows,fill_review_budget,add_alternative_window
    from scripts.public_context_budget import measure,packed_input_tokens
    from scripts.total_chat_budget import LIMIT,RESERVE,MIN_OUTPUT
    korean=[];agreement=[];paired_windows=[];dual_windows=[];second_times=[]
    support={p:{t:[] for t in (0,10)} for p in ("shortlist","korean_gated","shortlist_fallback")}
    support_pairs={p:{t:[] for t in (0,10)} for p in support}
    def record_support(primary,second,gold,source,negative):
        for policy,grid in support.items():
            for threshold,items in grid.items():
                result=supported_candidate(primary,second,policy=policy,threshold=threshold)
                candidate=item(result,gold,source,negative)
                items.append(candidate)
                if not negative:
                    base=next((p for p in primary if p["margin"]>=threshold),None)
                    before=item(base,gold,source,False)
                    ok=lambda x:x["text_exact"] and x["source_exact"] and x["margin"] is not None and x["margin"]>=threshold
                    support_pairs[policy][threshold].append((ok(before),ok(candidate)))
    if token_counter is None:
        import tiktoken
        tokenizer=tiktoken.get_encoding("o200k_base")
        def token_counter(text):
            return len(tokenizer.encode(text,disallowed_special=()))
    for row,source in cases:
        q=row["question"];negative=bool(row["is_impossible"])
        gold={norm(a) for a in answer_texts(row) if norm(a)}
        cache={};t=perf_counter()
        oracle=best_candidate(q,docs[source],scorer,cache)
        out["oracle_chunked"].append(item(oracle,gold,source,negative))
        if negative and second_scorer is not None:
            start=perf_counter()
            other_ranked=ranked_candidates(q,docs[source],second_scorer,{})
            other=other_ranked[0] if other_ranked else None
            second_times.append((perf_counter()-start)*1000)
            record_support(ranked_candidates(q,docs[source],scorer,cache),other_ranked,gold,source,True)
            korean.append(item(other,gold,source,True))
            agree=oracle if oracle and other and norm(oracle["text"])==norm(other["text"]) and oracle["source"]==other["source"] else None
            agreement.append(item(agree,gold,source,True))
        for name,(kind,mode,k) in policies.items():
            if negative:
                # Do not label retrieval across other documents as unanswerable.
                out[name].append(item(oracle,gold,source,True))
                continue
            backend,embedder=backends[kind]
            hits,_,_=retrieve(backend,embedder,q,mode,k)
            pred=best_candidate(q,hits,scorer,cache)
            out[name].append(item(pred,gold,source,False))
            if name=="semantic_hybrid_k4":
                # Fixed rank prior and staged QA, not learned probabilities.
                ranked=ranked_candidates(q,hits,scorer,cache,rank_penalty=2.0)
                prior=ranked[0] if ranked else None
                raw_gold=[a for a in answer_texts(row) if a.strip()]
                baseline=qa_window(hits,prior)
                expanded=fill_review_budget(q,hits,prior,ranked,lambda question,rs:packed_input_tokens(question,rs,token_counter),limit=LIMIT-RESERVE-MIN_OUTPUT)
                bw=measure(q,baseline,source,raw_gold,token_counter)["packed"]
                ew=measure(q,expanded,source,raw_gold,token_counter)["packed"]
                paired_windows.append({"lost":bw["fit_and_gold"] and not ew["fit_and_gold"],"gained":ew["fit_and_gold"] and not bw["fit_and_gold"]})
                dual=expanded
                if second_scorer is not None:
                    start=perf_counter()
                    other_ranked=ranked_candidates(q,hits,second_scorer,{},rank_penalty=2.0)
                    other=other_ranked[0] if other_ranked else None
                    second_times.append((perf_counter()-start)*1000)
                    korean.append(item(other,gold,source,False))
                    record_support(ranked,other_ranked,gold,source,False)
                    agree=prior if prior and other and norm(prior["text"])==norm(other["text"]) and prior["source"]==other["source"] else None
                    agreement.append(item(agree,gold,source,False))
                    dual=add_alternative_window(q,hits,expanded,other_ranked,lambda question,rs:packed_input_tokens(question,rs,token_counter),limit=LIMIT-RESERVE-MIN_OUTPUT)
                dw=measure(q,dual,source,raw_gold,token_counter)["packed"]
                dual_windows.append({"lost":ew["fit_and_gold"] and not dw["fit_and_gold"],"gained":dw["fit_and_gold"] and not ew["fit_and_gold"]})
                for name2,windows in (("lexical320_k2",sentence_windows(q,hits)),("qa320_k1",baseline),("qa_fill_budget",expanded),("qa_dual_budget",dual)):
                    wire=measure(q,windows,source,raw_gold,token_counter)["packed"]
                    window_items.append({"policy":name2,"fit":wire["estimated_fit"],"gold":wire["gold_retained"],
                        "fit_gold":wire["fit_and_gold"],"tokens":wire["input_and_schema_tokens"],"returned":bool(windows)})
                early=best_candidate(q,hits[:2],scorer,cache)
                stop=bool(early and early["margin"]>=10)
                if not stop:early=pred
                out[variants[0]].append(item(prior,gold,source,False))
                out[variants[1]].append(item(early,gold,source,False))
                early_work.append({"baseline_chunks":len(hits),"scored_chunks":min(2,len(hits)) if stop else len(hits),
                    "early_stop":stop,"lost_correct":bool(pred and pred["margin"]>=10 and pred["source"]==source and norm(pred["text"]) in gold and
                        not (early and early["margin"]>=10 and early["source"]==source and norm(early["text"]) in gold))})
        if negative:
            for name in variants:out[name].append(item(oracle,gold,source,True))
        calls+=len(cache);times.append((perf_counter()-t)*1000)
        if len(times)%12==0 or len(times)==len(cases):
            import sys
            print(f"retrieved QA: {len(times)}/{len(cases)} paired cases processed",file=sys.stderr,flush=True)
    fresh=document_holdout(rows,positive=12,negative=0,exclude_contexts=chosen)
    fresh_docs={};fresh_cases=[]
    for row in fresh:
        source=hashlib.sha256(row["context"].encode()).hexdigest()
        fresh_docs[source]=chunk_pages([(1,row["context"])],source,source,size=1000,step=800)
        fresh_cases.append((row,source))
    fresh_backend=LocalSearchBackend([r for group in fresh_docs.values() for r in group],semantic)
    paired=[]
    for i,(row,source) in enumerate(fresh_cases):
        q=row["question"];gold={norm(a) for a in answer_texts(row) if norm(a)}
        hits,_,_=retrieve(fresh_backend,semantic,q,"hybrid",4)
        obs={}
        for policy in (("full","staged") if i%2==0 else ("staged","full")):
            start=perf_counter()
            if policy=="full":
                cache={};candidate=best_candidate(q,hits,scorer,cache);n=len(cache)
            else:candidate,n=staged_candidate(q,hits,scorer)
            elapsed=(perf_counter()-start)*1000
            info=item(candidate,gold,source,False)
            obs[policy]={"ms":elapsed,"pairs":n,"correct":info["text_exact"] and info["source_exact"] and info["margin"] is not None and info["margin"]>=10,
                "returned":info["margin"] is not None and info["margin"]>=10}
        paired.append(obs)
    real_stage={"cases":len(paired),"threshold":10,"scope":"fresh positive contexts, 12-document retrieval pool, local QA stage only",
        "policies":{p:{"mean_ms":mean(x[p]["ms"] for x in paired),"pairs":sum(x[p]["pairs"] for x in paired),
            "correct":sum(x[p]["correct"] for x in paired),"wrong":sum(x[p]["returned"] and not x[p]["correct"] for x in paired)} for p in ("full","staged")},
        "lost_correct":sum(x["full"]["correct"] and not x["staged"]["correct"] for x in paired),"promotion_allowed":False}
    return {"scope":"v26 document-disjoint public KLUE cohort; retrieved positives, shared oracle negatives; local extractive QA only",
        "actual_staged_fresh":real_stage,
        "post_retrieval_windows":{"scope":"paired v26 positives; offline review only; local QA inference cost excluded from serialization; no answer generated",
            "policies":{name:{k:mean(x[k] for x in window_items if x["policy"]==name) for k in ("fit","gold","fit_gold","tokens","returned")} for name in ("lexical320_k2","qa320_k1","qa_fill_budget","qa_dual_budget")},
            "lost_baseline_fit_gold":sum(x["lost"] for x in paired_windows),"gained_fit_gold":sum(x["gained"] for x in paired_windows),
            "dual_lost_fill_fit_gold":sum(x["lost"] for x in dual_windows),"dual_gained_fit_gold":sum(x["gained"] for x in dual_windows),"promotion_allowed":False},
        "korean_retrieved_comparison":({"model":KOREAN_MODEL,"scope":"same v26 positives and oracle negatives; same rank prior; agreement requires same normalized answer and source; second model margin uncalibrated",
            "korean":[summarize(korean,t) for t in (0,10)],"agreement_primary_margin":[summarize(agreement,t) for t in (0,10)],
            "second_model_mean_ms":mean(second_times),"promotion_allowed":False} if second_scorer is not None else None),
        "supported_qa_comparison":({"scope":"fixed candidate policies, same retrieved positives and oracle negatives; no threshold tuning or semantic guarantee",
            "policies":{p:[{**summarize(items,t),"lost_primary_correct":sum(a and not b for a,b in support_pairs[p][t]),
                "gained_primary_correct":sum(b and not a for a,b in support_pairs[p][t])} for t,items in grid.items()] for p,grid in support.items()},
            "promotion_allowed":False} if second_scorer is not None else None),
        "model":QA_MODEL,"embedding":E5_MODEL,"positive_cases":sum(not bool(r["is_impossible"]) for r,_ in cases),"negative_oracle_cases":sum(bool(r["is_impossible"]) for r,_ in cases),
        "scored_unique_chunk_question_pairs":calls,"mean_paired_workload_ms":mean(times),
        "policies":{n:[summarize(v,t) for t in (0,10)] for n,v in out.items()},
        "early_stop_workload":{"cases":len(early_work),"baseline_chunks":sum(x["baseline_chunks"] for x in early_work),
            "candidate_chunks":sum(x["scored_chunks"] for x in early_work),"early_stops":sum(x["early_stop"] for x in early_work),
            "lost_correct_at_margin10":sum(x["lost_correct"] for x in early_work),
            "note":"simulated QA pair count using shared cached scores; not a latency claim"},
        "external_paid_calls":0,"promotion_allowed":False}

def main():
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1":raise RuntimeError("public CI only")
    import torch
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download,snapshot_download
    torch.set_num_threads(2)
    data=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename="mrc/validation-00000-of-00001.parquet",token=False)
    patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","sentencepiece.bpe.model","spm.model","model.safetensors","added_tokens.json","vocab.txt"]
    paths=[snapshot_download(repo_id=m["repo"],revision=m["revision"],allow_patterns=patterns,token=False) for m in (E5_MODEL,QA_MODEL,KOREAN_MODEL)]
    os.environ["HF_HUB_OFFLINE"]="1"
    report=evaluate(pq.read_table(data).to_pylist(),E5(paths[0]),load(paths[1],shortlist=6),second_scorer=load(paths[2],shortlist=6))
    with Path("v28-retrieved-qa.json").open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
