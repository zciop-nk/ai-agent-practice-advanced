"""Train a small listwise Korean answer ranker on disjoint public contexts.
No causal model, paid API, private documents, test-label tuning or production promotion.
"""
import gc
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import mean
from time import perf_counter

from scripts.eval_v25_dense import MODEL as E5_MODEL,E5,document_holdout
from scripts.eval_v14_mrc_span import MODEL as QA_MODEL,KOREAN_MODEL,load,norm
from scripts.eval_v28_retrieved_qa import ranked_candidates,supported_candidate
from scripts.eval_generative_qa import prepare_cases,assess,summarize
from scripts.eval_candidate_selector import collect_candidates,ceiling,result
from scripts.eval_v8_public import DATA_REV

EPOCHS=100
LR=.15
L2=.02

def context_key(row):
    return hashlib.sha256(" ".join(row["context"].split()).encode()).hexdigest()

def split(rows):
    paired=document_holdout(rows)
    fresh=document_holdout(rows,positive=12,negative=6,exclude_contexts=paired)
    train=document_holdout(rows,positive=48,negative=24,exclude_contexts=[*paired,*fresh])
    sets=[{context_key(r) for r in group} for group in (train,paired,fresh)]
    if any(sets[i]&sets[j] for i in range(3) for j in range(i)):
        raise ValueError("overlapping training and acceptance contexts")
    return train,paired,fresh

def grams(text):
    s=norm(text)
    return {s[i:i+2] for i in range(len(s)-1)}

def overlap(query,text):
    q=grams(query)
    return len(q&grams(text))/max(1,len(q))

def signals(group):
    by={}
    for p in group:
        for i,a in enumerate(p.get("alternatives") or [p]):
            k=(p["source"],norm(a["text"]))
            value=(a["margin"],p["rank"],i+1)
            if k not in by or value[0]-2*(value[1]-1)>by[k][0]-2*(by[k][1]-1):
                by[k]=value
    return by

def feature_rows(question,primary,korean,candidates):
    """Features depend only on questions, model scores and observed evidence."""
    a,b=signals(primary),signals(korean)
    best_a=max((p["margin"] for p in primary),default=-30)
    best_b=max((p["margin"] for p in korean),default=-30)
    margin=lambda x:math.tanh(x/10)
    q=norm(question)
    # Shared evidence-quality features are included in the abstention choice.
    rows=[[1.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,margin(best_a),margin(best_b),0.,0.,0.]]
    for p in candidates:
        key=(p["source"],norm(p["text"]))
        x,y=a.get(key),b.get(key)
        text=p["text"];local=p["context"][max(0,p["start"]-160):min(len(p["context"]),p["end"]+160)]
        # Raw logits from distinct checkpoints are never added together.
        row=[0.,float(x is not None),float(y is not None),
             margin(x[0]) if x else -1.,margin(y[0]) if y else -1.,
             1/x[1] if x else 0.,1/y[1] if y else 0.,
             1/x[2] if x else 0.,1/y[2] if y else 0.,
             overlap(question,local),overlap(question,text),min(len(norm(text)),40)/40,
             float(bool(norm(text)) and norm(text) in q),
             margin(best_a),margin(best_b),
             margin(p["primary_margin"]) if p["primary_margin"] is not None else -1.,
             float(any(ch.isdigit() for ch in text)),
             float(any(ch.isdigit() for ch in text) and any(w in question for w in ("몇","얼마","언제","년도","연도","수량")))]
        rows.append(row)
    if any(not math.isfinite(x) for row in rows for x in row):raise ValueError("nonfinite feature")
    return rows

def targets(case,candidates):
    if case["negative"]:return [0]
    gold={norm(a) for a in case["gold"] if norm(a)}
    exact=[i for i,p in enumerate(candidates,1) if p["source"]==case["source"] and norm(p["text"]) in gold]
    # A missing correct candidate is an abstention target, not a false label for a distractor.
    return exact or [0]

def softmax(scores):
    peak=max(scores);weights=[math.exp(v-peak) for v in scores];den=sum(weights)
    return [v/den for v in weights]

def logits(weights,rows):
    if not rows or any(len(row)!=len(weights) for row in rows):raise ValueError("feature dimension mismatch")
    return [sum(w*x for w,x in zip(weights,row)) for row in rows]

def train_ranker(examples):
    """Deterministic multi-positive listwise cross entropy; fixed hyperparameters."""
    if not examples:raise ValueError("no training examples")
    dim=len(examples[0][0][0]);w=[0.]*dim
    for rows,gold in examples:
        if not gold or any(type(i) is not int or not 0<=i<len(rows) for i in gold) or any(len(r)!=dim for r in rows):
            raise ValueError("invalid labeled training group")
    for _ in range(EPOCHS):
        grad=[0.]*dim
        for rows,gold in examples:
            scores=logits(w,rows);probs=softmax(scores);good=softmax([scores[i] for i in gold])
            for j,row in enumerate(rows):
                for k,v in enumerate(row):grad[k]+=probs[j]*v
            for j,p in zip(gold,good):
                for k,v in enumerate(rows[j]):grad[k]-=p*v
        w=[value-LR*(g/len(examples)+L2*value) for value,g in zip(w,grad)]
    if not all(math.isfinite(x) for x in w):raise ValueError("nonfinite trained weights")
    return w

def pick(weights,features,candidates,*,min_gap=0.):
    if len(features)!=len(candidates)+1 or not math.isfinite(min_gap) or min_gap<0:raise ValueError("invalid inference options")
    scores=logits(weights,features)
    if not candidates:return None
    i=max(range(1,len(scores)),key=lambda j:(scores[j],-j))
    if scores[i]<=scores[0]+min_gap:return None
    return candidates[i-1]

def score_cases(cases,primary,korean):
    measured=[]
    for i,c in enumerate(cases,1):
        q=c["question"];rows=c["rows"];start=perf_counter()
        a=ranked_candidates(q,rows,primary,{},rank_penalty=2)
        b=ranked_candidates(q,rows,korean,{},rank_penalty=2)
        candidates=collect_candidates(rows,a,b)
        features=feature_rows(q,a,b,candidates)
        measured.append({"case":c,"candidates":candidates,"features":features,
            "primary":next((p for p in a if p["margin"]>=0),None),
            "korean_gated":supported_candidate(a,b,policy="korean_gated",threshold=0),
            "qa_ms":(perf_counter()-start)*1000})
        if i%12==0 or i==len(cases):print(f"ranker features: {i}/{len(cases)}",flush=True)
    return measured

def evaluate(weights,measured):
    policies={p:[] for p in ("primary","korean_gated","learned","learned_gap1")}
    times=[];ceilings=[]
    for x in measured:
        c=x["case"];start=perf_counter()
        learned=pick(weights,x["features"],x["candidates"])
        conservative=pick(weights,x["features"],x["candidates"],min_gap=1.)
        rank_ms=(perf_counter()-start)*1000
        preds={"primary":x["primary"],"korean_gated":x["korean_gated"],"learned":learned,"learned_gap1":conservative}
        for name,p in preds.items():
            policies[name].append(assess(c,c["rows"],result(p),input_tokens=0,output_tokens=0,elapsed=0))
        times.append({"qa_ms":x["qa_ms"],"rank_ms":rank_ms,"retrieval_ms":c["retrieval_ms"],
                      "pipeline_ms":x["qa_ms"]+rank_ms+c["retrieval_ms"]})
        if not c["negative"]:ceilings.append(ceiling(c,x["candidates"]))
    reports={}
    for name,items in policies.items():
        report=summarize(items)
        # Encoder-only architecture: no misleading zero-token 800-budget or generation timing claim.
        for k in ("actual_local_token_fit_rate","mean_local_total_tokens","max_local_total_tokens",
                  "mean_generation_batch_share_ms","median_generation_batch_share_ms"):
            report.pop(k,None)
        base=policies["korean_gated"]
        report["lost_baseline_correct"]=sum(a["grounded_exact"] and not b["grounded_exact"] for a,b in zip(base,items))
        report["gained_baseline_correct"]=sum(b["grounded_exact"] and not a["grounded_exact"] for a,b in zip(base,items))
        reports[name]=report
    return {"candidate_exact_ceiling":mean(ceilings),
            "mean_pipeline_ms":{k:mean(x[k] for x in times) for k in times[0]},"policies":reports}

def main():
    output=Path("learned-ranker.json")
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1" or output.exists():raise RuntimeError("public CI only")
    import torch
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download,snapshot_download
    torch.set_num_threads(2)
    data=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename="mrc/validation-00000-of-00001.parquet",token=False)
    patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","model.safetensors","vocab.txt","sentencepiece.bpe.model","spm.model","added_tokens.json"]
    paths=[snapshot_download(repo_id=m["repo"],revision=m["revision"],allow_patterns=patterns,token=False) for m in (E5_MODEL,QA_MODEL,KOREAN_MODEL)]
    os.environ["HF_HUB_OFFLINE"]="1"
    rows=pq.read_table(data).to_pylist()
    train,paired,fresh=split(rows)
    semantic=E5(paths[0])
    groups=[prepare_cases(rows,semantic,chosen=group) for group in (train,paired,fresh)]
    del semantic;gc.collect()
    primary=load(paths[1],shortlist=6);korean=load(paths[2],shortlist=6)
    print("training cohort",flush=True)
    train_data=score_cases(groups[0],primary,korean)
    # Train once, on training labels only; evaluation cohorts cannot change weights or thresholds.
    weights=train_ranker([(x["features"],targets(x["case"],x["candidates"])) for x in train_data])
    print("paired acceptance cohort",flush=True)
    paired_report=evaluate(weights,score_cases(groups[1],primary,korean))
    print("fresh acceptance cohort",flush=True)
    fresh_report=evaluate(weights,score_cases(groups[2],primary,korean))
    report={"scope":"document-disjoint training and two acceptance cohorts; retrieved positives, oracle negatives",
            "models":[E5_MODEL,QA_MODEL,KOREAN_MODEL],"data_revision":DATA_REV,
            "training":{"positive":48,"negative":24,"epochs":EPOCHS,"lr":LR,"l2":L2,"weights":weights},
            "paired":paired_report,"fresh":fresh_report,"external_paid_calls":0,
            "token_scope":"encoder-only, no causal tokens; not provider LIVE or total token budget","promotion_allowed":False}
    with output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main()
