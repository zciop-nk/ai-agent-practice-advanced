"""Independent larger multilingual reader comparison, public CI only."""
import gc
import json
import os
from pathlib import Path
from statistics import mean
from time import perf_counter

from scripts.eval_v14_mrc_span import MODEL as QA_MODEL,KOREAN_MODEL,load,norm
from scripts.eval_v25_dense import MODEL as E5_MODEL,E5,document_holdout
from scripts.eval_v28_retrieved_qa import ranked_candidates,supported_candidate
from scripts.eval_generative_qa import prepare_cases,assess,summarize
from scripts.eval_candidate_selector import collect_candidates,ceiling,result
from scripts.eval_v8_public import DATA_REV

LARGE={"repo":"deepset/xlm-roberta-large-squad2","revision":"7d2eebf9a0858a7b622006ef9ab4d956aba25bb2","license":"CC-BY-4.0","training":"SQuAD 2.0, not claimed Korean trained"}
MODELS=(QA_MODEL,KOREAN_MODEL,LARGE)

def fuse(groups,*,threshold=0.):
    """Reciprocal rank fusion over actual spans, gated by null-trained readers.
    Scores are ranks within a model, never mixed raw logits.
    """
    if len(groups)!=3:raise ValueError("three readers required")
    gates={(p["source"],p["rank"]) for group in (groups[0],groups[2]) for p in group if p["margin"]>=threshold}
    votes={};choices={}
    for group in groups:
        ranked=[]
        for p in group:
            for i,a in enumerate(p.get("alternatives") or [p]):
                ranked.append((a["margin"]-2*(p["rank"]-1),-p["rank"],-i,{**a,"source":p["source"],"rank":p["rank"]}))
        seen=set()
        position=0
        for _,_,_,p in sorted(ranked,key=lambda x:x[:3],reverse=True):
            k=(p["source"],norm(p["text"]))
            if not k[1] or k in seen:continue
            seen.add(k);position+=1
            if (p["source"],p["rank"]) not in gates:continue
            if k not in choices:choices[k]=p
            votes[k]=votes.get(k,0.)+1/(5+position)
    return choices[max(votes,key=lambda k:votes[k])] if votes else None

def score_reader(cases,scorer,label):
    records=[]
    for i,c in enumerate(cases,1):
        started=perf_counter()
        ranks=ranked_candidates(c["question"],c["rows"],scorer,{},rank_penalty=2)
        records.append((ranks,(perf_counter()-started)*1000))
        if i%12==0 or i==len(cases):print(f"{label}: {i}/{len(cases)}",flush=True)
    return records

def evaluate(cases,records):
    if len(records)!=3 or any(len(r)!=len(cases) for r in records):raise ValueError("unpaired results")
    policies={p:[] for p in ("primary","korean_gated","large","large_gate10","large_gated_korean","three_reader_fusion","three_reader_fusion_gate10")}
    upper=[];costs=[]
    for i,c in enumerate(cases):
        a,b,d=[r[i][0] for r in records]
        started=perf_counter()
        preds={"primary":next((p for p in a if p["margin"]>=0),None),
               "korean_gated":supported_candidate(a,b,policy="korean_gated",threshold=0),
               "large":next((p for p in d if p["margin"]>=0),None),
               "large_gate10":next((p for p in d if p["margin"]>=10),None),
               "large_gated_korean":supported_candidate(d,b,policy="korean_gated",threshold=0),
               "three_reader_fusion":fuse((a,b,d)),
               "three_reader_fusion_gate10":fuse((a,b,d),threshold=10)}
        select_ms=(perf_counter()-started)*1000
        for name,p in preds.items():
            policies[name].append(assess(c,c["rows"],result(p),input_tokens=0,output_tokens=0,elapsed=0))
        if not c["negative"]:
            base=collect_candidates(c["rows"],a,b)
            added=collect_candidates(c["rows"],d,[])
            upper.append({"baseline":ceiling(c,base),"large":ceiling(c,added),"union":ceiling(c,[*base,*added])})
        costs.append({"primary_ms":records[0][i][1],"korean_ms":records[1][i][1],
                      "large_ms":records[2][i][1],"selection_ms":select_ms,"retrieval_ms":c["retrieval_ms"]})
    reports={}
    for name,items in policies.items():
        m=summarize(items)
        for k in ("actual_local_token_fit_rate","mean_local_total_tokens","max_local_total_tokens",
                  "mean_generation_batch_share_ms","median_generation_batch_share_ms"):m.pop(k,None)
        base=policies["korean_gated"]
        m["lost_baseline_correct"]=sum(x["grounded_exact"] and not y["grounded_exact"] for x,y in zip(base,items))
        m["gained_baseline_correct"]=sum(y["grounded_exact"] and not x["grounded_exact"] for x,y in zip(base,items))
        reports[name]=m
    return {"candidate_exact_ceiling":{k:mean(x[k] for x in upper) for k in upper[0]},
            "mean_stage_ms":{k:mean(x[k] for x in costs) for k in costs[0]},"policies":reports}

def main():
    output=Path("large-reader.json")
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1" or output.exists():raise RuntimeError("public CI only")
    import torch
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download,snapshot_download
    torch.set_num_threads(2)
    data=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename="mrc/validation-00000-of-00001.parquet",token=False)
    patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","model.safetensors","vocab.txt","sentencepiece.bpe.model","spm.model","added_tokens.json"]
    paths=[snapshot_download(repo_id=m["repo"],revision=m["revision"],allow_patterns=patterns,token=False) for m in (E5_MODEL,*MODELS)]
    os.environ["HF_HUB_OFFLINE"]="1"
    # Fail early on tokenizer conversion or missing offset dependencies, before scoring other readers.
    from transformers import AutoTokenizer
    for model,path in zip(MODELS,paths[1:]):
        tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_fast=True)
        if not tokenizer.is_fast:raise ValueError("offset tokenizer required: "+model["repo"])
        probe=tokenizer("수도는 어디인가?", "서울은 대한민국의 수도이다.", return_offsets_mapping=True)
        if not any(seq==1 and b>a for seq,(a,b) in zip(probe.sequence_ids(),probe["offset_mapping"])):
            raise ValueError("context offset preflight failed: "+model["repo"])
        print("tokenizer preflight PASS: "+model["repo"],flush=True)
        del tokenizer
    rows=pq.read_table(data).to_pylist()
    paired=document_holdout(rows);fresh=document_holdout(rows,positive=12,negative=6,exclude_contexts=paired)
    semantic=E5(paths[0])
    cohorts=[prepare_cases(rows,semantic,chosen=x) for x in (paired,fresh)]
    del semantic;gc.collect()
    records=[[],[]]
    # Sequential model loading limits memory, no causal generation.
    for model,path in zip(MODELS,paths[1:]):
        scorer=load(path,shortlist=6)
        for i,cases in enumerate(cohorts):records[i].append(score_reader(cases,scorer,model["repo"]))
        del scorer;gc.collect()
    report={"scope":"same paired 48/24 and document-disjoint fresh 12/6; oracle negatives; fixed policies",
            "models":MODELS,"data_revision":DATA_REV,
            "paired":evaluate(cohorts[0],records[0]),"fresh":evaluate(cohorts[1],records[1]),
            "token_scope":"encoder inference; no causal model or provider token budget claim",
            "external_paid_calls":0,"promotion_allowed":False}
    with output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main()
