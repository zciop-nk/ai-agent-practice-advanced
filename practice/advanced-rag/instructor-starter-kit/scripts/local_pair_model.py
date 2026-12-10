"""Optional, administrator-configured local cross-encoder. No automatic model downloads.

Requires locally installed torch and transformers and a reviewed sequence-classification
checkpoint with a single relevance logit. Not a default serverless dependency.
"""
from functools import lru_cache
from pathlib import Path
from threading import Lock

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
    def score(pairs):
        if not 1<=len(pairs)<=16:
            raise ValueError("invalid pair batch")
        result=[]
        with lock, torch.inference_mode():
            for i in range(0,len(pairs),4):
                batch=pairs[i:i+4]
                inputs=tokenizer([q for q,_ in batch],[d for _,d in batch],
                                 padding=True,truncation=True,max_length=512,return_tensors="pt")
                logits=model(**inputs).logits
                if tuple(logits.shape)!=(len(batch),1):
                    raise ValueError("invalid cross-encoder output")
                result.extend(logits[:,0].tolist())
        return result
    return score
