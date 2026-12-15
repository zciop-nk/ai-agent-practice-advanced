"""Independent calibration of adapted QA, with retrieval-shaped training windows.
Public CI only. No validation labels for training or threshold selection.
"""
import gc,json,math,os,tempfile
from pathlib import Path
from statistics import mean
from scripts.eval_adapted_reader import (training_rows,literal_spans,span_labels,fit,
    POSITIVE,NEGATIVE)
from scripts.eval_v8_public import DATA_REV
from scripts.eval_v25_dense import MODEL as E5_MODEL,E5,document_holdout
from scripts.eval_v14_mrc_span import MODEL as QA_MODEL,KOREAN_MODEL,load,norm
from scripts.eval_generative_qa import prepare_cases,assess,summarize
from scripts.eval_candidate_selector import result
from scripts.eval_v28_retrieved_qa import supported_candidate
from scripts.eval_large_reader import score_reader

CAL_POS=48
CAL_NEG=24
THRESHOLDS=(-12,-8,-4,-2,0,2,4,6,8,10,12,16,20)

def lexical_overlap(q,text):
    def grams(t):
        s=norm(t)
        return {s[i:i+2] for i in range(len(s)-1)}
    g=grams(q)
    return len(g&grams(text))/max(1,len(g))

def relevant_training_window(tokenizer,row):
    """Choose most question-relevant full gold window or annotated impossible window.
    Never label an answerable window without its full gold as impossible.
    """
    spans=literal_spans(row)
    encoded=tokenizer(row["question"],row["context"],truncation="only_second",max_length=384,stride=96,
                      return_overflowing_tokens=True,return_offsets_mapping=True)
    candidates=[]
    for i,ids in enumerate(encoded["input_ids"]):
        seq=encoded.sequence_ids(i);offsets=encoded["offset_mapping"][i]
        cls=ids.index(tokenizer.cls_token_id)
        labels=(cls,cls) if row["is_impossible"] else span_labels(offsets,seq,cls,spans)
        if labels is None:continue
        positions=[(a,b) for (a,b),s in zip(offsets,seq) if s==1 and b>a]
        if not positions:continue
        text=row["context"][positions[0][0]:positions[-1][1]]
        example={**{k:encoded[k][i] for k in tokenizer.model_input_names if k in encoded},
                 "start_positions":labels[0],"end_positions":labels[1]}
        candidates.append((lexical_overlap(row["question"],text),-i,example))
    return max(candidates,key=lambda x:x[:2])[2] if candidates else None

def select(primary,adapted,threshold,*,primary_gate=None):
    if not math.isfinite(threshold):raise ValueError("invalid threshold")
    gates={(p["source"],p["rank"]) for p in primary if primary_gate is None or p["margin"]>=primary_gate}
    return next((p for p in adapted if p["margin"]>=threshold and
                 (primary_gate is None or (p["source"],p["rank"]) in gates)),None)

def metrics(cases,records,threshold,gate=None):
    if len(records)!=3 or any(len(r)!=len(cases) for r in records):raise ValueError("unpaired evaluation")
    items=[]
    for c,a,d in zip(cases,records[0],records[2]):
        p=select(a[0],d[0],threshold,primary_gate=gate)
        items.append(assess(c,c["rows"],result(p),input_tokens=0,output_tokens=0,elapsed=0))
    return clean_summary(items)

def clean_summary(items):
    m=summarize(items)
    for key in ("actual_local_token_fit_rate","mean_local_total_tokens","max_local_total_tokens",
                "mean_generation_batch_share_ms","median_generation_batch_share_ms"):m.pop(key,None)
    return m

def choose_threshold(cases,records):
    """Fixed predeclared utility; choose on calibration data only.
    Report if no candidate satisfies the stringent risk cap; never relax silently.
    """
    grid=[]
    for gate in (None,0,10):
        for threshold in THRESHOLDS:
            m=metrics(cases,records,threshold,gate)
            grid.append({"threshold":threshold,"primary_gate":gate,**m})
    feasible=[m for m in grid if m["negative_oracle_answer_rate"]<=.05 and m["wrong_answer_rate"]<=.05]
    # Avoid returning an all-abstain solution as a success.
    feasible=[m for m in feasible if m["grounded_exact_match"]>0]
    pool=feasible or grid
    selected=max(pool,key=lambda m:(m["grounded_exact_match"]-.5*m["wrong_answer_rate"]-.5*m["negative_oracle_answer_rate"],
                                m["grounded_exact_match"],-m["negative_oracle_answer_rate"],-m["wrong_answer_rate"]))
    return {"risk_cap_met":bool(feasible),"selected":selected,"grid":grid}

def compare(cases,records,config):
    items=[]
    for c,a,b in zip(cases,records[0],records[1]):
        p=supported_candidate(a[0],b[0],policy="korean_gated",threshold=0)
        items.append(assess(c,c["rows"],result(p),input_tokens=0,output_tokens=0,elapsed=0))
    return {"baseline":clean_summary(items),
            "adapted_uncalibrated":metrics(cases,records,0),
            "adapted_primary_gate":metrics(cases,records,-12,0),
            "adapted_calibrated":metrics(cases,records,config["threshold"],config["primary_gate"]),
            "mean_stage_ms":{name:mean(x[1] for x in r) for name,r in zip(("primary","base_korean","adapted"),records)}}

def main():
    output=Path("calibrated-reader.json")
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1" or output.exists():raise RuntimeError("public CI only")
    import torch
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download,snapshot_download
    torch.set_num_threads(2)
    def data(split):
        path=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,
                             filename=f"mrc/{split}-00000-of-00001.parquet",token=False)
        return pq.read_table(path).to_pylist()
    validation=data("validation");train_data=data("train")
    train=training_rows(train_data,validation)
    calibration=training_rows(train_data,[*validation,*train],positive=CAL_POS,negative=CAL_NEG)
    paired=document_holdout(validation)
    fresh=document_holdout(validation,positive=12,negative=6,exclude_contexts=paired)
    patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","model.safetensors","vocab.txt","sentencepiece.bpe.model","spm.model","added_tokens.json"]
    paths=[snapshot_download(repo_id=m["repo"],revision=m["revision"],allow_patterns=patterns,token=False)
           for m in (E5_MODEL,QA_MODEL,KOREAN_MODEL)]
    os.environ["HF_HUB_OFFLINE"]="1"
    semantic=E5(paths[0])
    cohorts=[prepare_cases(validation,semantic,chosen=group) for group in (calibration,paired,fresh)]
    del semantic;gc.collect()
    records=[[],[],[]]
    def score(path,label):
        scorer=load(path,shortlist=6)
        for i,cases in enumerate(cohorts):records[i].append(score_reader(cases,scorer,label))
        del scorer;gc.collect()
    score(paths[1],"primary");score(paths[2],"base-korean")
    with tempfile.TemporaryDirectory() as tmp:
        training=fit(paths[2],train,tmp,encoder=relevant_training_window)
        gc.collect();score(tmp,"adapted-relevant-window")
    config=choose_threshold(cohorts[0],records[0])
    report={"scope":"train and calibration disjoint from all validation contexts and each other; same paired and fresh retrieved cohorts; oracle negatives",
            "data_revision":DATA_REV,"models":[QA_MODEL,KOREAN_MODEL],"training":training,
            "calibration":config,"paired":compare(cohorts[1],records[1],config["selected"]),
            "fresh":compare(cohorts[2],records[2],config["selected"]),
            "external_paid_calls":0,"promotion_allowed":False}
    with output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps({**report,"calibration":{k:v for k,v in config.items() if k!="grid"}},indent=2),flush=True)
if __name__=="__main__":main()
