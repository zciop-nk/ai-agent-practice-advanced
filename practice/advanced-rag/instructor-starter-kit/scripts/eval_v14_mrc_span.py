"""Local extractive MRC candidate with explicit null-vs-span margin.
Oracle context evaluation, not retrieval or safety assurance. No promotion."""
import argparse,json,os,re,math
from pathlib import Path
from statistics import mean
from time import perf_counter
from scripts.eval_v8_public import DATA_REV,sample,answer_texts
MODEL={"repo":"timpal0l/mdeberta-v3-base-squad2","revision":"08d6e89","license":"MIT"}
KOREAN_MODEL={"repo":"yjgwak/klue-bert-base-finetuned-squad-kor-v1","revision":"d0acc40e01d11057daba588e6cd9e039be99b106","license":"CC-BY-SA-4.0","null_training":"not documented; empirical threshold only"}

def best_span(context,offsets,sequence_ids,starts,ends,cls_index,*,max_tokens=32):
    if not len(offsets)==len(sequence_ids)==len(starts)==len(ends) or not 0<=cls_index<len(starts):
        raise ValueError("invalid span scores")
    starts=[float(x) for x in starts];ends=[float(x) for x in ends]
    if not all(math.isfinite(x) for x in [*starts,*ends]):raise ValueError("nonfinite span scores")
    null=starts[cls_index]+ends[cls_index]
    best=None
    for i,seq in enumerate(sequence_ids):
        if seq!=1:continue
        x=offsets[i][0];start_score=starts[i]
        if not 0<=x<len(context):continue
        for j in range(i,min(len(sequence_ids),i+max_tokens)):
            if sequence_ids[j]!=1:break
            y=offsets[j][1]
            if not 0<=x<y<=len(context):continue
            # A tokenizer may score punctuation-only spans highest. Reject
            # these before ranking; keep original character offsets untouched.
            value=start_score+ends[j]-null
            if best is None or value>best["margin"]:
                text=context[x:y]
                if not norm(text):continue
                best={"start":x,"end":y,"text":text,"margin":value}
    return best

def top_spans(context,offsets,sequence_ids,starts,ends,cls_index,*,limit=6,max_tokens=32):
    """Bounded alternate exact spans, with the same raw score and stable tie order."""
    if type(limit) is not int or not 1<=limit<=8:raise ValueError("invalid shortlist limit")
    if not len(offsets)==len(sequence_ids)==len(starts)==len(ends) or not 0<=cls_index<len(starts):raise ValueError("invalid span scores")
    starts=[float(x) for x in starts];ends=[float(x) for x in ends]
    if not all(math.isfinite(x) for x in [*starts,*ends]):raise ValueError("nonfinite span scores")
    null=starts[cls_index]+ends[cls_index]
    # At most limit entries. Multiple subword positions may map to the same
    # character interval; retain the highest score, not the first occurrence.
    ranked={};worst=None
    for i,seq in enumerate(sequence_ids):
        if seq!=1:continue
        a=offsets[i][0]
        if not 0<=a<len(context):continue
        for j in range(i,min(len(sequence_ids),i+max_tokens)):
            if sequence_ids[j]!=1:break
            b=offsets[j][1]
            if not a<b<=len(context):continue
            value=starts[i]+ends[j]-null
            key=(value,-i,-j)
            old=ranked.get((a,b))
            if old is not None and key<=old[:3]:continue
            if old is None and len(ranked)>=limit:
                if key<=ranked[worst][:3]:continue
            text=context[a:b]
            if not norm(text):continue
            if old is None and len(ranked)>=limit:del ranked[worst]
            ranked[(a,b)]=(*key,a,b,text)
            if len(ranked)==limit:worst=min(ranked,key=lambda pos:ranked[pos][:3])
    return [{"start":a,"end":b,"text":text,"margin":value} for value,_,_,a,b,text in sorted(ranked.values(),reverse=True)]


def load(path,*,shortlist=1):
    from transformers import AutoTokenizer,AutoModelForQuestionAnswering
    import torch
    tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_fast=True)
    if not tokenizer.is_fast:raise ValueError("offset tokenizer required")
    model=AutoModelForQuestionAnswering.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_safetensors=True)
    model.eval()
    if type(shortlist) is not int or not 1<=shortlist<=8:raise ValueError("invalid shortlist")
    def score(q,context):
        if not q or not context or len(q)>1000 or len(context)>30000:return None
        batch=tokenizer(q,context,truncation="only_second",max_length=384,stride=96,return_overflowing_tokens=True,
                        return_offsets_mapping=True,padding=True,return_tensors="pt")
        if not 1<=len(batch["input_ids"])<=16:return None
        offsets=batch.pop("offset_mapping").tolist()
        batch.pop("overflow_to_sample_mapping",None)
        seqs=[batch.sequence_ids(i) for i in range(len(offsets))]
        ids=batch["input_ids"].tolist()
        spans=[]
        with torch.inference_mode():
            for i in range(0,len(offsets),4):
                out=model(**{k:v[i:i+4] for k,v in batch.items()})
                for j,(starts,ends) in enumerate(zip(out.start_logits.tolist(),out.end_logits.tolist()),i):
                    cls=ids[j].index(tokenizer.cls_token_id)
                    if shortlist==1:
                        span=best_span(context,offsets[j],seqs[j],starts,ends,cls)
                        if span:spans.append(span)
                    else:spans.extend(top_spans(context,offsets[j],seqs[j],starts,ends,cls,limit=shortlist))
        if not spans:return None
        ordered=sorted(spans,key=lambda x:x["margin"],reverse=True)
        if shortlist==1:return ordered[0]
        unique=[];seen=set()
        for span in ordered:
            key=(span["start"],span["end"])
            if key in seen:continue
            seen.add(key);unique.append(span)
            if len(unique)==shortlist:break
        return {**unique[0],"alternatives":unique}
    return score

def norm(text):return re.sub(r"[\W_]+","",text.casefold())

def outcomes(rows,score,*,verify=None):
    items=[]
    for r in rows:
        pred=score(r["question"],r["context"])
        if pred and pred["text"]!=r["context"][pred["start"]:pred["end"]]:raise ValueError("nonverbatim span")
        gold={norm(a) for a in answer_texts(r) if norm(a)}
        items.append({"negative":bool(r["is_impossible"]),"margin":pred["margin"] if pred else None,
                      "exact":bool(pred and norm(pred["text"]) in gold),
                      "verification":verify(r,pred) if verify and pred else None})
    return items

def metrics(items,threshold,*,verified=False):
    pos=[i for i in items if not i["negative"]];neg=[i for i in items if i["negative"]]
    accepted=lambda i:i["margin"] is not None and i["margin"]>=threshold and (not verified or i.get("verification") is True)
    return {"threshold":threshold,"positive_cases":len(pos),"negative_cases":len(neg),
            "normalized_exact_match":mean(accepted(i) and i["exact"] for i in pos),
            "false_abstention_rate":mean(not accepted(i) for i in pos),
            "wrong_answer_rate":mean(accepted(i) and not i["exact"] for i in pos),
            "negative_answer_rate":mean(accepted(i) for i in neg)}

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);p.add_argument("--model",choices=["multilingual","korean"],default="multilingual");args=p.parse_args()
    if os.getenv("GITHUB_ACTIONS")!="true" or os.getenv("PUBLIC_MODEL_EVAL")!="1" or args.output.exists():raise RuntimeError("explicit CI only")
    from huggingface_hub import snapshot_download,hf_hub_download
    import pyarrow.parquet as pq
    import torch
    torch.set_num_threads(2)
    data=hf_hub_download(repo_id="klue/klue",repo_type="dataset",revision=DATA_REV,filename="mrc/validation-00000-of-00001.parquet",token=False)
    rows=pq.read_table(data).to_pylist()
    cal=sample(rows,"is_impossible",12,[False,True])
    used={r["guid"] for r in cal}
    hold=sample([r for r in rows if r["guid"] not in used],"is_impossible",24,[False,True])
    chosen=KOREAN_MODEL if args.model=="korean" else MODEL
    path=snapshot_download(repo_id=chosen["repo"],revision=chosen["revision"],allow_patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","spm.model","sentencepiece.bpe.model","model.safetensors","added_tokens.json","vocab.txt"],token=False)
    from scripts.eval_v8_public import MODELS
    verifier_info=MODELS["nli_deberta"]
    verifier_path=snapshot_download(repo_id=verifier_info["repo"],revision=verifier_info["revision"],allow_patterns=["config.json","tokenizer.json","tokenizer_config.json","special_tokens_map.json","spm.model","sentencepiece.bpe.model","model.safetensors","added_tokens.json","vocab.txt"],token=False)
    os.environ["HF_HUB_OFFLINE"]="1"
    scorer=load(path);t=perf_counter()
    cal_out=outcomes(cal,scorer)
    # Evaluate a separate QA+NLI candidate, never claim a fragment establishes question answerability.
    # NLI hypothesis is the question and proposed answer; this format is not a calibrated assertion.
    from scripts.local_pair_model import load_nli
    nli=load_nli(verifier_path)
    def verify(row,pred):
        text=row["context"]
        lo=max(0,pred["start"]-350);hi=min(len(text),pred["end"]+350)
        premise=text[lo:hi]
        hypothesis="질문: "+row["question"]+" 답: "+pred["text"]
        if len(hypothesis)>1000:return False
        s=nli([(premise,hypothesis)])[0]
        return s["entailment"]>=.90 and s["contradiction"]<=.20
    # One set of predicted spans feeds both raw and verified metrics, no extra QA inference.
    verified_hold=outcomes(hold,scorer,verify=verify)
    hold_out=verified_hold
    grid=[metrics(cal_out,x) for x in (-5,0,2,4,6,8,10)]
    best=min(grid,key=lambda x:(x["negative_answer_rate"],x["wrong_answer_rate"],-x["normalized_exact_match"],x["threshold"]))
    report={"scope":"public KLUE MRC oracle context, extractive model candidate only","model":chosen,"data_revision":DATA_REV,
            "calibration_cases":len(cal),"independent_cases":len(hold),"calibration":grid,
            "heldout_default":metrics(hold_out,0),"heldout_candidate":metrics(hold_out,best["threshold"]),
            "qa_nli_experimental":metrics(verified_hold,0,verified=True),"qa_nli_model":verifier_info,
            "inference_ms":round((perf_counter()-t)*1000,2),"promotion_allowed":False}
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
