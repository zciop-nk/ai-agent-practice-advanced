"""Independent dual-span candidate on oracle KLUE context. No runtime activation."""
import argparse,gc,json,os
from pathlib import Path
from time import perf_counter
from scripts.eval_v8_public import DATA_REV,sample,answer_texts
from scripts.eval_v14_mrc_span import MODEL,KOREAN_MODEL,load,norm,metrics

def fresh_rows(rows):
    cal=sample(rows,"is_impossible",12,[False,True])
    used={r["guid"] for r in cal}
    hold=sample([r for r in rows if r["guid"] not in used],"is_impossible",24,[False,True])
    used.update(r["guid"] for r in hold)
    # All prior MRC evaluations selected from the first 36 examples per class.
    chosen=sample([r for r in rows if r["guid"] not in used],"is_impossible",24,[False,True])
    if not (len(chosen)==48 and not used.intersection(r["guid"] for r in chosen)):raise AssertionError("scripts/eval_v17_span_agreement.py:15 check failed")
    return chosen

def evaluate(rows,first,second):
    if not len(rows)==len(first)==len(second):raise ValueError("score count mismatch")
    one=[];two=[];both=[]
    for row,a,b in zip(rows,first,second):
        gold={norm(x) for x in answer_texts(row) if norm(x)}
        def item(span):
            if span and span["text"]!=row["context"][span["start"]:span["end"]]:raise ValueError("invalid original offsets")
            return {"negative":bool(row["is_impossible"]),"margin":span["margin"] if span else None,
                    "exact":bool(span and norm(span["text"]) in gold)}
        x,y=item(a),item(b)
        one.append(x);two.append(y)
        # Exact raw span identity, not punctuation-stripping equality. No new answer text.
        agree=bool(a and b and a["start"]==b["start"] and a["end"]==b["end"] and a["text"]==b["text"])
        both.append({**x,"verification":agree and y["margin"] is not None and y["margin"]>=0})
    return {"multilingual":metrics(one,0),"korean":metrics(two,0),
            "both_same_span":metrics(both,0,verified=True),
            "strict_multilingual_margin":metrics(both,10,verified=True),
            "promotion_allowed":False}

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1" or args.output.exists():raise RuntimeError("explicit CI only")
    from huggingface_hub import snapshot_download,hf_hub_download
    import pyarrow.parquet as pq
    import torch
    torch.set_num_threads(2)
    data=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename="mrc/validation-00000-of-00001.parquet",token=False)
    rows=fresh_rows(pq.read_table(data).to_pylist())
    models=(MODEL,KOREAN_MODEL)
    paths=[snapshot_download(repo_id=m["repo"],revision=m["revision"],allow_patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","spm.model","sentencepiece.bpe.model","model.safetensors","added_tokens.json","vocab.txt"],token=False) for m in models]
    os.environ["HF_HUB_OFFLINE"]="1"
    scores=[];times=[]
    for path in paths:
        model=load(path);t=perf_counter()
        scores.append([model(row["question"],row["context"]) for row in rows])
        times.append(round((perf_counter()-t)*1000,2))
        del model;gc.collect()
    report={"scope":"independent 48 KLUE MRC oracle context cases, no generated answer or industrial safety claims","excluded_prior_cases":72,"models":models,"data_revision":DATA_REV,"inference_ms":times,"results":evaluate(rows,*scores)}
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
