"""공개 KLUE 검증 자료 및 공개 모델 평가. 별도 CI 전용, 실제 자료/키/모델 제공자 호출 없음."""
import hashlib
import json
import os
from statistics import mean
from time import perf_counter
from pathlib import Path

DATA_REV="349481ec73fff722f88e0453ca05c77a447d967c"
MODELS={
    "nli_deberta":{"repo":"MoritzLaurer/mDeBERTa-v3-base-mnli-xnli","revision":"704310ca0bb8eb15bca150fc1e11083cd423dd02","license":"MIT"},
    "cross":{"repo":"cross-encoder/mmarco-mMiniLMv2-L12-H384-v1","revision":"1427fd652930e4ba29e8149678df786c240d8825","license":"Apache-2.0"},
    "nli":{"repo":"MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli","revision":"0a71e92a985b6e1ad1828cf67ce9c459639c1dca","license":"MIT"}}
LABELS=("entailment","neutral","contradiction")

def sample(rows,field,count,labels):
    """고정 guid 해시 순서로 각 라벨 동일 수 선택; 부족하면 실패."""
    result=[]
    for label in labels:
        items=sorted((r for r in rows if r[field]==label),key=lambda x:hashlib.sha256(x["guid"].encode()).digest())
        if len(items)<count:raise ValueError("insufficient public labels")
        result.extend(items[:count])
    return result

def nli_metrics(rows,scorer):
    results=[]
    for i in range(0,len(rows),12):
        batch=rows[i:i+12]
        scores=scorer([(r["premise"],r["hypothesis"]) for r in batch])
        if len(scores)!=len(batch):raise ValueError("invalid score count")
        for row,s in zip(batch,scores):
            gold=LABELS[row["label"]]
            results.append((gold,s))
    calibration=results[::2];test=results[1::2]
    def rates(items,ent,contra,margin=0):
        decisions=[(g,s["entailment"]>=ent and s["contradiction"]<=contra and s["entailment"]-max(s["neutral"],s["contradiction"])>=margin) for g,s in items]
        pos=[a for g,a in decisions if g=="entailment"]
        neg=[a for g,a in decisions if g!="entailment"]
        return {"true_support_rate":mean(pos),"false_support_rate":mean(neg),
                "contradiction_false_support_rate":mean(a for g,a in decisions if g=="contradiction"),
                "neutral_false_support_rate":mean(a for g,a in decisions if g=="neutral")}
    grid=[{"entailment":e,"contradiction":c,**rates(calibration,e,c)}
          for e in (.70,.80,.90,.95) for c in (.10,.20)]
    best=min(grid,key=lambda x:(x["false_support_rate"],-x["true_support_rate"],-x["entailment"],x["contradiction"]))
    margin_grid=[{"entailment":e,"contradiction":c,"margin":m,**rates(calibration,e,c,m)}
                 for e in (.70,.80,.90,.95) for c in (.05,.10,.20) for m in (.4,.6,.8)]
    margin_best=min(margin_grid,key=lambda x:(x["contradiction_false_support_rate"],x["false_support_rate"],-x["true_support_rate"],-x["entailment"],x["contradiction"],-x["margin"]))
    return {"margin_candidate":margin_best,"heldout_margin_candidate":rates(test,margin_best["entailment"],margin_best["contradiction"],margin_best["margin"]),
            "cases":len(results),"accuracy":mean(max(s,key=s.get)==g for g,s in results),
            "confusion":{g:{p:sum(g==y and max(s,key=s.get)==p for y,s in results) for p in LABELS} for g in LABELS},
            "calibration_cases":len(calibration),"heldout_cases":len(test),"calibration_grid":grid,
            "candidate":best,"heldout_candidate":rates(test,best["entailment"],best["contradiction"]),
            "heldout_default":rates(test,.90,.20),"promotion_allowed":False}

def answer_texts(row):
    a=row["answers"]
    if isinstance(a,dict):return list(a["text"])
    return [x["text"] for x in a]

def mrc_metrics(rows,scorer):
    from agentic.retrieval import LocalHashEmbeddings,LocalSearchBackend
    from scripts.personal_ranking import select_personal,rank_full
    from scripts.personal_lexical import personal_bm25,personal_terms
    from rag_quality_v4.runtime import query
    from scripts.pdf_quality import chunk_pages
    # Oracle-context answers test independent of retrieval; global candidates for reranking.
    docs={};by_case={}
    for row in rows:
        text=row["context"]
        digest=hashlib.sha256(text.encode()).hexdigest()
        if digest not in docs:
            docs[digest]=chunk_pages([(1,text)],digest,digest,size=1000,step=800)
        by_case[row["guid"]]=docs[digest]
    pool=[d for group in docs.values() for d in group]
    emb=LocalHashEmbeddings();backend=LocalSearchBackend(pool,emb)
    from rag_quality_v4.review_candidates import review_window
    rr=[];ans=[];windows=[];window_sweep=[];batch_comparison=[]
    for row in rows:
        q=row["question"];gold=answer_texts(row)
        is_negative=bool(row["is_impossible"])
        source=by_case[row["guid"]]
        candidate=review_window(q,source,min_score=.20)
        for threshold in (.20,.35,.50,.65,.80):
            got=review_window(q,source,min_score=threshold)
            window_sweep.append({"case":row["guid"],"threshold":threshold,"negative":is_negative,"returned":bool(got),"gold":bool(got and not is_negative and any(a and a in got["excerpt"] for a in gold))})
        windows.append({"negative":is_negative,"returned":bool(candidate),"gold":bool(candidate and not is_negative and any(a and a in candidate["excerpt"] for a in gold))})
        if not is_negative:
            wanted={d["id"] for d in source if any(a and a in d["content"] for a in gold)}
            # Missing gold in all chunks remains a miss, not an excluded positive.
            dense=backend.search(emb.embed_query(q),[],8,keyword=False)
            sparse=[{**d,"channel":"keyword","rank":i,"similarity":None,"keyword_score":v} for i,(v,d) in enumerate(personal_bm25(personal_terms(q),backend.docs)[:8],1)]
            candidates=select_personal([{**d,"query_index":0} for d in dense+sparse],[q],"full_hybrid",k=8)
            if candidates:
                t=perf_counter();scores=scorer([(q,d["content"]) for d in candidates]);ms=(perf_counter()-t)*1000
                reranked=[d for _,d in sorted(zip(scores,candidates),key=lambda x:(-x[0],x[1]["id"]))]
            else:reranked=[];ms=0
            def hit(docs,k):return int(any(d["id"] in wanted for d in docs[:k]))
            expanded=rank_full(dense+sparse,q)[:16]
            t=perf_counter()
            expanded_scores=scorer([(q,d["content"]) for d in expanded]) if expanded else []
            expanded_ms=(perf_counter()-t)*1000
            if expanded and getattr(expanded_scores,"metrics",None) is not None:
                # Same actual model and identical pairs. Alternating order counters warm-up bias.
                pairs=[(q,d["content"]) for d in expanded]
                times={};outputs={}
                for sort_lengths in ((True,False) if len(rr)%2 else (False,True)):
                    start=perf_counter();out=scorer(pairs,sort_lengths=sort_lengths)
                    times[sort_lengths]=(perf_counter()-start)*1000;outputs[sort_lengths]=list(out)
                ranked_indices=lambda values:sorted(range(len(values)),key=lambda i:(-values[i],expanded[i]["id"]))
                batch_comparison.append({"sorted_ms":times[True],"original_ms":times[False],
                    "max_abs_score_delta":max(abs(x-y) for x,y in zip(outputs[True],outputs[False])),
                    "same_top4":ranked_indices(outputs[True])[:4]==ranked_indices(outputs[False])[:4]})
            expanded_ranked=[d for _,d in sorted(zip(expanded_scores,expanded),key=lambda x:(-x[0],x[1]["id"]))]
            from scripts.personal_lexical import exact_terms,count_term
            anchors=exact_terms(q)
            # Offline candidate: skip only if all candidates fit or exact-code evidence uniquely dominates the final set.
            skip=len(expanded)<=4 or bool(anchors and expanded and all(all(count_term(t,d["content"]) for t in anchors) for d in expanded[:4]) and not any(all(count_term(t,d["content"]) for t in anchors) for d in expanded[4:]))
            rr.append({"gold_missing_in_chunks":not wanted,"selective_skip":skip,
                       "selective_hit4":hit(expanded if skip else expanded_ranked,4),
                       "selective_pairs":0 if skip else len(expanded),
                       "candidate_hit8":hit(candidates,8),"baseline_hit4":hit(candidates,4),"reranked_hit4":hit(reranked,4),"rerank_ms":ms,
                       "expanded_hit16":hit(expanded,16),"expanded_rank_only_hit4":hit(expanded,4),"expanded_reranked_hit4":hit(expanded_ranked,4),"expanded_rerank_ms":expanded_ms,
                       "expanded_pairs":len(expanded),"candidate_pairs":len(candidates)})
        # No source text or generated excerpts in the result artifacts.
        for policy in ("baseline","hybrid"):
            out=query(q,source,strategy=policy,review_candidates=True)
            text="\n".join(t.get("excerpt") or "" for t in out["tasks"] if t.get("source_id"))
            review="\n".join((t.get("review_candidate") or {}).get("excerpt","") for t in out["tasks"])
            ans.append({"review_candidate":bool(review.strip()),"review_gold_span":not is_negative and any(a and a in review for a in gold),"policy":policy,"negative":is_negative,"abstained":out["decision"]=="ABSTAIN",
                        "gold_span_present":not is_negative and any(a and a in text for a in gold),
                        "elapsed_ms":out["usage"]["elapsed_ms"]})
    if not rr:raise ValueError("no usable answerable cases")
    def sweep_metrics(items,threshold):
        subset=[x for x in items if x["threshold"]==threshold]
        return {"threshold":threshold,"gold_span_rate":mean(x["gold"] for x in subset if not x["negative"]),
                "negative_candidate_rate":mean(x["returned"] for x in subset if x["negative"])}
    # Balanced deterministic alternating split within each answerability label.
    calibration_ids={r["guid"] for label in (False,True) for r in [x for x in rows if bool(x["is_impossible"])==label][::2]}
    calibration=[x for x in window_sweep if x["case"] in calibration_ids]
    holdout=[x for x in window_sweep if x["case"] not in calibration_ids]
    grid=[sweep_metrics(calibration,t) for t in (.20,.35,.50,.65,.80)]
    best=min(grid,key=lambda x:(x["negative_candidate_rate"],-x["gold_span_rate"],-x["threshold"]))
    return {"paired_batch_comparison":{"cases":len(batch_comparison),
                "mean_sorted_ms":mean(x["sorted_ms"] for x in batch_comparison) if batch_comparison else None,
                "mean_original_ms":mean(x["original_ms"] for x in batch_comparison) if batch_comparison else None,
                "same_top4_rate":mean(x["same_top4"] for x in batch_comparison) if batch_comparison else None,
                "max_abs_score_delta":max((x["max_abs_score_delta"] for x in batch_comparison),default=None)},
            "review_window_calibration":grid,"review_window_heldout":sweep_metrics(holdout,best["threshold"]),
            "review_window_only":{"gold_span_rate":mean(x["gold"] for x in windows if not x["negative"]),
               "negative_candidate_rate":mean(x["returned"] for x in windows if x["negative"]),"promotion_allowed":False},
            "gold_missing_in_chunks":sum(x["gold_missing_in_chunks"] for x in rr),
            "selective_rerank_candidate":{"hit4":mean(x["selective_hit4"] for x in rr),"skipped_cases":sum(x["selective_skip"] for x in rr),
                  "mean_pairs":mean(x["selective_pairs"] for x in rr),"promotion_allowed":False},
            "expanded_rank_only_hit4":mean(x["expanded_rank_only_hit4"] for x in rr),
            "mean_expanded_pairs":mean(x["expanded_pairs"] for x in rr),"mean_candidate_pairs":mean(x["candidate_pairs"] for x in rr),
            "rerank_cases":len(rr),"candidate_hit8":mean(x["candidate_hit8"] for x in rr),
            "baseline_hit4":mean(x["baseline_hit4"] for x in rr),"reranked_hit4":mean(x["reranked_hit4"] for x in rr),
            "mean_rerank_ms":mean(x["rerank_ms"] for x in rr),
            "expanded_hit16":mean(x["expanded_hit16"] for x in rr),"expanded_reranked_hit4":mean(x["expanded_reranked_hit4"] for x in rr),"expanded_mean_ms":mean(x["expanded_rerank_ms"] for x in rr),
            "oracle_context_answer":{p:{"answerable":sum(not x["negative"] for x in ans if x["policy"]==p),
              "unanswerable":sum(x["negative"] for x in ans if x["policy"]==p),
              "gold_span_rate":mean(x["gold_span_present"] for x in ans if x["policy"]==p and not x["negative"]),
              "review_gold_span_rate":mean(x["review_gold_span"] for x in ans if x["policy"]==p and not x["negative"]),
              "negative_review_candidate_rate":mean(x["review_candidate"] for x in ans if x["policy"]==p and x["negative"]),
              "false_abstention_rate":mean(x["abstained"] for x in ans if x["policy"]==p and not x["negative"]),
              "unanswerable_abstention_rate":mean(x["abstained"] for x in ans if x["policy"]==p and x["negative"])}
              for p in ("baseline","hybrid")},"promotion_allowed":False}

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kind",choices=["cross","nli","nli_deberta"],required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1":raise RuntimeError("explicit CI evaluation only")
    if a.output.exists():raise ValueError("new report required")
    from huggingface_hub import snapshot_download,hf_hub_download
    import pyarrow.parquet as pq
    from scripts.local_pair_model import load_cross_encoder,load_nli
    import torch
    torch.set_num_threads(2)
    model=MODELS[a.kind];config="nli" if a.kind.startswith("nli") else "mrc"
    data=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename=config+"/validation-00000-of-00001.parquet",token=False)
    rows=pq.read_table(data).to_pylist()
    path=snapshot_download(repo_id=model["repo"],revision=model["revision"],allow_patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","sentencepiece.bpe.model","spm.model","model.safetensors","added_tokens.json"],token=False)
    os.environ["HF_HUB_OFFLINE"]="1"
    t=perf_counter()
    if a.kind.startswith("nli"):
        picked=sample(rows,"label",20,[0,1,2]);result=nli_metrics(picked,load_nli(path))
    else:
        picked=sample(rows,"is_impossible",12,[False,True]);scorer=load_cross_encoder(path);result=mrc_metrics(picked,scorer)
        from scripts.eval_v24_rerank import evaluate
        result["fresh_corpus_rerank"]=evaluate(rows,scorer)
    report={"model":model,"data":{"repo":"klue/klue","revision":DATA_REV,"config":config,"split":"validation","license":"CC-BY-SA-4.0","sample_count":len(picked)},
            "scope":"public validation sample; not industrial-safety or LIVE accuracy; not full benchmark",
            "duration_ms":round((perf_counter()-t)*1000,2),"result":result}
    with a.output.open("x",encoding="utf-8") as stream:json.dump(report,stream,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
