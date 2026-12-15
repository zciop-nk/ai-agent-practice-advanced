"""Adapt the Korean reader itself using the pinned KLUE train split.
Public CPU evaluation only. No heldout labels, no checkpoint publication or automatic promotion.
"""
import gc
import hashlib
import json
import os
import random
import tempfile
from pathlib import Path
from statistics import mean
from time import perf_counter
from scripts.eval_v8_public import DATA_REV,answer_texts
from scripts.eval_v25_dense import MODEL as E5_MODEL,E5,document_holdout
from scripts.eval_v14_mrc_span import MODEL as QA_MODEL,KOREAN_MODEL,load
from scripts.eval_v28_retrieved_qa import supported_candidate
from scripts.eval_generative_qa import prepare_cases,assess,summarize
from scripts.eval_candidate_selector import collect_candidates,ceiling,result
from scripts.eval_large_reader import score_reader

POSITIVE=256
NEGATIVE=128
EPOCHS=2
BATCH=8
SEED=43
LR=2e-5

def context_key(row):
    return hashlib.sha256(" ".join(row["context"].split()).encode()).hexdigest()

def literal_spans(row):
    if row["is_impossible"]:return []
    context=row["context"];answers=row["answers"]
    entries=([{"text":t,"answer_start":a} for t,a in zip(answers["text"],answers.get("answer_start",[]))]
             if isinstance(answers,dict) else answers)
    found=set()
    for item in entries:
        text=item["text"];a=item.get("answer_start")
        if type(a) is int and 0<=a<=len(context)-len(text) and text and context[a:a+len(text)]==text:
            found.add((a,a+len(text)))
    if not found:
        for text in answer_texts(row):
            if text and context.count(text)==1:
                a=context.index(text);found.add((a,a+len(text)))
    return sorted(found)

def training_rows(rows,heldout,positive=POSITIVE,negative=NEGATIVE):
    used={context_key(r) for r in heldout};used_guid={r["guid"] for r in heldout}
    out=[]
    for label,n in ((False,positive),(True,negative)):
        if n==0:continue
        count=0
        for row in sorted((r for r in rows if bool(r["is_impossible"])==label),
                          key=lambda r:hashlib.sha256(r["guid"].encode()).digest()):
            if row["guid"] in used_guid:continue
            key=context_key(row)
            if key in used or not row["question"] or not row["context"] or len(row["question"])>1000:continue
            if not label and not literal_spans(row):continue
            used.add(key);used_guid.add(row["guid"]);out.append(row);count+=1
            if count==n:break
        if count!=n:raise ValueError("insufficient disjoint labeled training contexts")
    return out

def span_labels(offsets,sequence_ids,cls,spans):
    """Train on exact character boundaries; no fuzzy span or partial answer labels."""
    for a,b in spans:
        starts=[i for i,(x,y) in enumerate(offsets) if sequence_ids[i]==1 and x==a and x<y]
        ends=[i for i,(x,y) in enumerate(offsets) if sequence_ids[i]==1 and y==b and x<y]
        for i in starts:
            for j in ends:
                if i<=j and j-i<32:return i,j
    return None

def encode_training(tokenizer,row):
    spans=literal_spans(row)
    encoded=tokenizer(row["question"],row["context"],truncation="only_second",max_length=384,stride=96,
                      return_overflowing_tokens=True,return_offsets_mapping=True)
    for i,ids in enumerate(encoded["input_ids"]):
        cls=ids.index(tokenizer.cls_token_id)
        labels=(cls,cls) if row["is_impossible"] else span_labels(encoded["offset_mapping"][i],encoded.sequence_ids(i),cls,spans)
        if labels is None:continue
        return {**{k:encoded[k][i] for k in tokenizer.model_input_names if k in encoded},
                "start_positions":labels[0],"end_positions":labels[1]}
    return None

def fit(path,rows,target,*,encoder=encode_training):
    import torch
    from transformers import AutoTokenizer,AutoModelForQuestionAnswering
    torch.manual_seed(SEED);rng=random.Random(SEED)
    tokenizer=AutoTokenizer.from_pretrained(path,use_fast=True,local_files_only=True,trust_remote_code=False)
    model=AutoModelForQuestionAnswering.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_safetensors=True)
    if not tokenizer.is_fast or model.config.model_type!="bert":raise ValueError("expected fast BERT reader")
    examples=[];counts={"positive":0,"negative":0,"unrepresentable":0}
    for row in rows:
        ex=encoder(tokenizer,row)
        if ex is None:counts["unrepresentable"]+=1;continue
        examples.append(ex);counts["negative" if row["is_impossible"] else "positive"]+=1
    if counts["positive"]<POSITIVE*.8 or counts["negative"]!=NEGATIVE:raise ValueError("training label coverage too low")
    for p in model.parameters():p.requires_grad_(False)
    for layer in model.bert.encoder.layer[-2:]:
        for p in layer.parameters():p.requires_grad_(True)
    for p in model.qa_outputs.parameters():p.requires_grad_(True)
    trainable=[p for p in model.parameters() if p.requires_grad]
    optimizer=torch.optim.AdamW(trainable,lr=LR,weight_decay=.01)
    losses=[];start=perf_counter()
    for epoch in range(EPOCHS):
        rng.shuffle(examples)
        # Frozen layers remain deterministic; train only the final two encoder blocks and QA head.
        model.eval();model.bert.encoder.layer[-2:].train();model.qa_outputs.train()
        for i in range(0,len(examples),BATCH):
            group=examples[i:i+BATCH]
            batch=tokenizer.pad([{k:v for k,v in x.items() if k not in ("start_positions","end_positions")} for x in group],
                                padding=True,return_tensors="pt")
            for k in ("start_positions","end_positions"):batch[k]=torch.tensor([x[k] for x in group],dtype=torch.long)
            optimizer.zero_grad(set_to_none=True)
            loss=model(**batch).loss
            if not torch.isfinite(loss):raise ValueError("nonfinite reader training loss")
            loss.backward();torch.nn.utils.clip_grad_norm_(trainable,1.)
            optimizer.step();losses.append(float(loss.detach()))
            if len(losses)%8==0:print(f"reader training: epoch {epoch+1}/{EPOCHS}, step {len(losses)}",flush=True)
    model.eval();model.save_pretrained(target,safe_serialization=True);tokenizer.save_pretrained(target)
    return {**counts,"epochs":EPOCHS,"steps":len(losses),"mean_loss":mean(losses),"lr":LR,
            "trainable_parameters":sum(p.numel() for p in trainable),"elapsed_ms":(perf_counter()-start)*1000}

def evaluate(cases,records):
    if len(records)!=3 or any(len(x)!=len(cases) for x in records):raise ValueError("unpaired records")
    policies={p:[] for p in ("base_korean_gated","adapted","adapted_gate10","adapted_korean_gated")}
    ceilings=[];latencies=[]
    for i,c in enumerate(cases):
        a,b,d=[x[i][0] for x in records]
        preds={"base_korean_gated":supported_candidate(a,b,policy="korean_gated",threshold=0),
               "adapted":next((p for p in d if p["margin"]>=0),None),
               "adapted_gate10":next((p for p in d if p["margin"]>=10),None),
               "adapted_korean_gated":supported_candidate(a,d,policy="korean_gated",threshold=0)}
        for name,p in preds.items():
            policies[name].append(assess(c,c["rows"],result(p),input_tokens=0,output_tokens=0,elapsed=0))
        if not c["negative"]:
            ceilings.append({"base_union":ceiling(c,collect_candidates(c["rows"],a,b)),
                             "adapted_union":ceiling(c,collect_candidates(c["rows"],a,d))})
        latencies.append({"primary_ms":records[0][i][1],"base_korean_ms":records[1][i][1],
                          "adapted_ms":records[2][i][1],"retrieval_ms":c["retrieval_ms"]})
    reports={}
    for name,items in policies.items():
        metrics=summarize(items)
        for k in ("actual_local_token_fit_rate","mean_local_total_tokens","max_local_total_tokens",
                  "mean_generation_batch_share_ms","median_generation_batch_share_ms"):metrics.pop(k,None)
        base=policies["base_korean_gated"]
        metrics["lost_baseline_correct"]=sum(x["grounded_exact"] and not y["grounded_exact"] for x,y in zip(base,items))
        metrics["gained_baseline_correct"]=sum(y["grounded_exact"] and not x["grounded_exact"] for x,y in zip(base,items))
        reports[name]=metrics
    return {"candidate_exact_ceiling":{k:mean(x[k] for x in ceilings) for k in ceilings[0]},
            "mean_stage_ms":{k:mean(x[k] for x in latencies) for k in latencies[0]},"policies":reports}

def main():
    output=Path("adapted-reader.json")
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1" or output.exists():raise RuntimeError("public CI only")
    import torch
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download,snapshot_download
    torch.set_num_threads(2)
    def dataset(split):
        path=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename=f"mrc/{split}-00000-of-00001.parquet",token=False)
        return pq.read_table(path).to_pylist()
    validation=dataset("validation");train=training_rows(dataset("train"),validation)
    paired=document_holdout(validation);fresh=document_holdout(validation,positive=12,negative=6,exclude_contexts=paired)
    patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","model.safetensors","vocab.txt","sentencepiece.bpe.model","spm.model","added_tokens.json"]
    paths=[snapshot_download(repo_id=m["repo"],revision=m["revision"],allow_patterns=patterns,token=False)
           for m in (E5_MODEL,QA_MODEL,KOREAN_MODEL)]
    os.environ["HF_HUB_OFFLINE"]="1"
    semantic=E5(paths[0]);cohorts=[prepare_cases(validation,semantic,chosen=x) for x in (paired,fresh)]
    del semantic;gc.collect()
    records=[[],[]]
    def score(path,label):
        scorer=load(path,shortlist=6)
        for i,cases in enumerate(cohorts):records[i].append(score_reader(cases,scorer,label))
        del scorer;gc.collect()
    # Base and adapted models use identical retrieval results and inference settings.
    score(paths[1],"primary");score(paths[2],"base-korean")
    with tempfile.TemporaryDirectory() as tmp:
        stats=fit(paths[2],train,tmp)
        gc.collect();score(tmp,"adapted-korean")
    report={"scope":"KLUE train adaptation, all validation contexts excluded; paired 48/24 and fresh 12/6 retrieved evaluation; oracle negatives",
            "data_revision":DATA_REV,"models":[QA_MODEL,KOREAN_MODEL],"training":stats,
            "paired":evaluate(cohorts[0],records[0]),"fresh":evaluate(cohorts[1],records[1]),
            "token_scope":"encoder only, not provider LIVE budget","external_paid_calls":0,"promotion_allowed":False}
    with output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main()
