from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from time import sleep
from agentic.agents import RunCtx
from scripts.eval_v14_nli_ensemble import independent,second_independent

def test_same_embedding_batch_concurrent_single_call():
    ctx=RunCtx(store=None,backend=None,tools=None,harness=None,thread_id="fixture",owner="fixture")
    ctx.batched=SimpleNamespace(cache={},base=SimpleNamespace(embed_documents=lambda q:[[1.0] for _ in q]))
    calls=[]
    def paid(kind,key,fn,**kw):
        calls.append(key);sleep(.01);return fn()
    ctx.paid=paid
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _:ctx.vectors(["a","b"]),range(16)))
    assert calls==["embed:0"] and ctx.batched.cache=={"a":[1.0],"b":[1.0]}

def test_second_holdout_excludes_prior():
    rows=[{"guid":f"{label}-{i}","label":label} for label in range(3) for i in range(120)]
    a=independent(rows);b=second_independent(rows)
    assert len(a)==len(b)==120
    assert not {r["guid"] for r in a}&{r["guid"] for r in b}
