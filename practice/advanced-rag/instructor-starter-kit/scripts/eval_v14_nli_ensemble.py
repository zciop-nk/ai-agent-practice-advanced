"""Disjoint KLUE NLI evaluation: compare two fixed public models and agreement.
CI only. No text or per-example score export. No automatic promotion."""
import argparse,json,os
from pathlib import Path
from statistics import mean
from time import perf_counter
from scripts.eval_v8_public import DATA_REV,MODELS,LABELS,sample

def independent(rows):
    previous={r["guid"] for r in sample(rows,"label",20,[0,1,2])}
    chosen=sample([r for r in rows if r["guid"] not in previous],"label",40,[0,1,2])
    if not (not previous.intersection(r["guid"] for r in chosen)):raise AssertionError("scripts/eval_v14_nli_ensemble.py:12 check failed")
    return chosen

def second_independent(rows):
    used={r["guid"] for r in sample(rows,"label",20,[0,1,2])}|{r["guid"] for r in independent(rows)}
    chosen=sample([r for r in rows if r["guid"] not in used],"label",40,[0,1,2])
    if not (len(chosen)==120 and not used.intersection(r["guid"] for r in chosen)):raise AssertionError("scripts/eval_v14_nli_ensemble.py:18 check failed")
    return chosen

def metrics(gold,accept):
    return {"true_support_rate":mean(a for g,a in zip(gold,accept) if g=="entailment"),
            "false_support_rate":mean(a for g,a in zip(gold,accept) if g!="entailment"),
            "contradiction_false_support_rate":mean(a for g,a in zip(gold,accept) if g=="contradiction"),
            "neutral_false_support_rate":mean(a for g,a in zip(gold,accept) if g=="neutral")}
def supported(s,threshold=.90):
    return s["entailment"]>=threshold and s["contradiction"]<=.20

def evaluate(rows,a,b):
    if not len(rows)==len(a)==len(b) or not rows:raise ValueError("invalid scores")
    gold=[LABELS[r["label"]] for r in rows]
    avg=[{k:(x[k]+y[k])/2 for k in LABELS} for x,y in zip(a,b)]
    # Fixed policies, not calibrated on this independent sample.
    # Fast rejection only: never bypass expensive verifier for an accepted answer.
    selected=[x["contradiction"]<=.20 and x["entailment"]>=.30 for x in a]
    cascade=[use and supported(y) for use,y in zip(selected,b)]
    return {"minilm":{"accuracy":mean(max(s,key=s.get)==g for s,g in zip(a,gold)),**metrics(gold,[supported(x) for x in a])},
            "mdeberta":{"accuracy":mean(max(s,key=s.get)==g for s,g in zip(b,gold)),**metrics(gold,[supported(x) for x in b])},
            "mean_scores":{"accuracy":mean(max(s,key=s.get)==g for s,g in zip(avg,gold)),**metrics(gold,[supported(x) for x in avg])},
            "both_support":metrics(gold,[supported(x) and supported(y) for x,y in zip(a,b)]),
            "cascade_reject_only":{**metrics(gold,cascade),"strong_model_fraction":mean(selected),"fast_rejected":sum(not x for x in selected)},
            "promotion_allowed":False}

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);p.add_argument("--second-holdout",action="store_true");args=p.parse_args()
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1" or args.output.exists():raise RuntimeError("explicit CI only, new report required")
    from huggingface_hub import snapshot_download,hf_hub_download
    import pyarrow.parquet as pq
    import torch,gc
    from scripts.local_pair_model import load_nli
    torch.set_num_threads(2)
    data=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename="nli/validation-00000-of-00001.parquet",token=False)
    rows=(second_independent if args.second_holdout else independent)(pq.read_table(data).to_pylist())
    paths={k:snapshot_download(repo_id=MODELS[k]["repo"],revision=MODELS[k]["revision"],allow_patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","sentencepiece.bpe.model","spm.model","model.safetensors","added_tokens.json"],token=False) for k in ("nli","nli_deberta")}
    os.environ["HF_HUB_OFFLINE"]="1"
    scores={};times={}
    for k,path in paths.items():
        scorer=load_nli(path);t=perf_counter();scores[k]=[]
        for i in range(0,len(rows),12):
            scores[k].extend(scorer([(r["premise"],r["hypothesis"]) for r in rows[i:i+12]]))
        times[k]=round((perf_counter()-t)*1000,2)
        del scorer;load_nli.cache_clear();gc.collect()
    report={"scope":"independent disjoint KLUE NLI validation subset; no industrial safety claims","cases":len(rows),
            "excluded_prior_cases":180 if args.second_holdout else 60,"data_revision":DATA_REV,"models":{k:MODELS[k] for k in paths},"inference_ms":times,
            "result":evaluate(rows,scores["nli"],scores["nli_deberta"])}
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
