"""Optional, administrator-configured local cross-encoder. No automatic model downloads.

Requires locally installed torch and transformers and a reviewed sequence-classification
checkpoint with a single relevance logit. Not a default serverless dependency.
"""
from functools import lru_cache
from pathlib import Path
from threading import Lock
from time import perf_counter
from scripts.pair_windows import MeasuredScores,premise_windows,reduce_windows,measurements

@lru_cache(maxsize=1)
def load_cross_encoder(model_dir):
    path=Path(model_dir).expanduser().resolve()
    if not path.is_dir() or not (path/"config.json").is_file():
        raise ValueError("local cross-encoder checkpoint required")
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    tokenizer=AutoTokenizer.from_pretrained(str(path),local_files_only=True,trust_remote_code=False)
    model=AutoModelForSequenceClassification.from_pretrained(
        str(path),local_files_only=True,trust_remote_code=False,use_safetensors=True)
    if model.config.num_labels!=1:
        raise ValueError("cross-encoder must have one relevance logit")
    model.eval()
    lock=Lock()
    def score(pairs, *, sort_lengths=True):
        if not 1<=len(pairs)<=16:
            raise ValueError("invalid pair batch")
        result=[None]*len(pairs)
        cap=min(512,int(getattr(model.config,"max_position_embeddings",512)))
        wait=perf_counter()
        with lock, torch.inference_mode():
            started=perf_counter()
            # Similar lengths share a batch, reducing padding. Restore the original score order.
            order=sorted(range(len(pairs)),key=lambda i:len(pairs[i][0])+len(pairs[i][1])) if sort_lengths else list(range(len(pairs)))
            for i in range(0,len(order),4):
                indices=order[i:i+4]
                batch=[pairs[j] for j in indices]
                inputs=tokenizer([q for q,_ in batch],[d for _,d in batch],
                                 padding=True,truncation="only_second",max_length=min(512,int(getattr(model.config,"max_position_embeddings",512))),return_tensors="pt")
                logits=model(**inputs).logits
                if tuple(logits.shape)!=(len(batch),1):
                    raise ValueError("invalid cross-encoder output")
                for j,value in zip(indices,logits[:,0].tolist()):result[j]=value
        return MeasuredScores(result,measurements(wait,started,len(pairs),len(pairs),cap))
    return score

@lru_cache(maxsize=1)
def load_nli(model_dir):
    """Use a reviewed local 3-way NLI checkpoint with explicit semantic labels.
    No weight download, pickle weights, remote model code or implicit label order.
    """
    path=Path(model_dir).expanduser().resolve()
    if not path.is_dir() or not (path/"config.json").is_file():
        raise ValueError("local NLI checkpoint required")
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    tokenizer=AutoTokenizer.from_pretrained(str(path),local_files_only=True,trust_remote_code=False)
    model=AutoModelForSequenceClassification.from_pretrained(
        str(path),local_files_only=True,trust_remote_code=False,use_safetensors=True)
    labels={int(k):str(v).strip().lower() for k,v in model.config.id2label.items()}
    if set(labels)!={0,1,2} or set(labels.values())!={"entailment","neutral","contradiction"}:
        raise ValueError("NLI checkpoint must expose explicit 3-way semantic labels")
    model.eval()
    lock=Lock()
    def score(pairs):
        if not 1<=len(pairs)<=48:
            raise ValueError("NLI batch exceeds bound")
        cap=min(512,int(getattr(model.config,"max_position_embeddings",512)))
        wait=perf_counter()
        with lock,torch.inference_mode():
            started=perf_counter()
            windows=[];owners=[]
            def fits(p,q):
                return len(tokenizer(p,q,truncation=False)["input_ids"])<=cap
            for i,(premise,hypothesis) in enumerate(pairs):
                if len(premise)>12000 or len(hypothesis)>1000:
                    raise ValueError("NLI input exceeds bound")
                for window in premise_windows(premise,hypothesis,fits):
                    windows.append((window,hypothesis));owners.append(i)
                if len(windows)>96:raise ValueError("NLI total window budget exceeded")
            grouped=[[] for _ in pairs]
            for i in range(0,len(windows),4):
                batch=windows[i:i+4]
                inputs=tokenizer([p for p,_ in batch],[q for _,q in batch],padding=True,truncation=False,return_tensors="pt")
                if inputs["input_ids"].shape[-1]>cap:raise ValueError("NLI token budget exceeded")
                logits=model(**inputs).logits
                if tuple(logits.shape)!=(len(batch),3):
                    raise ValueError("invalid NLI output")
                for owner,probabilities in zip(owners[i:i+4],torch.softmax(logits,dim=-1).tolist()):
                    grouped[owner].append({labels[j]:p for j,p in enumerate(probabilities)})
            result=[reduce_windows(scores) for scores in grouped]
        return MeasuredScores(result,measurements(wait,started,len(pairs),len(windows),cap))
    return score


def agreement_scores(first,second):
    """Both checkpoints must support a pair; either may veto by contradiction."""
    import math
    if len(first)!=len(second):raise ValueError("NLI ensemble count mismatch")
    values=[]
    for a,b in zip(first,second):
        for s in (a,b):
            if set(s)!={"entailment","neutral","contradiction"} or not all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in s.values()) or abs(sum(s.values())-1)>.001:
                raise ValueError("invalid NLI ensemble probabilities")
        e=min(a["entailment"],b["entailment"])
        c=max(a["contradiction"],b["contradiction"])
        n=1-e-c
        if n<-.001:raise ValueError("inconsistent NLI ensemble scores")
        values.append({"entailment":e,"contradiction":c,"neutral":max(0,n)})
    return values

@lru_cache(maxsize=1)
def load_nli_agreement(first_dir,second_dir):
    if Path(first_dir).resolve()==Path(second_dir).resolve():raise ValueError("distinct checkpoints required")
    first=load_nli(first_dir);second=load_nli(second_dir)
    def score(pairs):
        a=first(pairs);b=second(pairs)
        return MeasuredScores(agreement_scores(a,b),{"mode":"agreement","first":a.metrics,"second":b.metrics})
    return score

def configured_nli():
    import os
    mode=os.getenv("RAG_NLI_POLICY","single")
    first=os.environ["RAG_LOCAL_NLI_DIR"]
    if mode=="single":return load_nli(first)
    if mode=="agreement":return load_nli_agreement(first,os.environ["RAG_LOCAL_NLI_SECOND_DIR"])
    raise ValueError("invalid NLI policy")
