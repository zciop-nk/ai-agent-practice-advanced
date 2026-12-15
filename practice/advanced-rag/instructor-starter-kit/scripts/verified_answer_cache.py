"""Process-local bounded answer cache; always retrieve/authorize again before reuse."""
import copy
import hashlib
import json
import os
import secrets
import threading
import time
from collections import OrderedDict

class AnswerCache:
    def __init__(self,limit=64,ttl=120,clock=time.monotonic):
        if type(limit) is not int or limit<1 or not 0<ttl<=3600:raise ValueError("invalid cache bounds")
        self.limit,self.ttl,self.clock=limit,ttl,clock
        self.salt=secrets.token_bytes(32)
        self.items=OrderedDict();self.lock=threading.Lock()
    def key(self,state,cap,kwargs):
        # Hash the complete current evidence and configuration; never retain raw credential or question keys.
        scope={k:v for k,v in os.environ.items() if k.startswith(("DB_","RAG_","CHAT_","OPENAI_","POC_","RETRIEVAL_","LIVE_"))}
        raw=json.dumps({"scope":scope,"state":{k:state.get(k) for k in ("question","previous_question","search_question","route","evidence","verification_evidence","answer_policy")},
                        "cap":cap,"kwargs":kwargs},ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
        return hashlib.blake2b(raw.encode(),key=self.salt,digest_size=32).digest()
    def get(self,key):
        with self.lock:
            item=self.items.get(key)
            if item is None:return None
            if item[0]<=self.clock():
                self.items.pop(key,None);return None
            self.items.move_to_end(key)
            return copy.deepcopy(item[1])
    def put(self,key,result):
        if result.get("verification_status")!="PASSED" or result.get("answer_status") not in ("ANSWER","PARTIAL") or result.get("recovery_status") or (result.get("usage") or {}).get("truncated") is True or (result.get("usage") or {}).get("empty_answer") is True:
            return
        budget=((result.get("usage") or {}).get("answer_policy") or {}).get("chat_budget")
        # Never let a cached result conceal an unsuccessful/unknown budget run.
        if budget is not None and budget.get("status")!="ACTUAL_FITS":return
        value={k:copy.deepcopy(result[k]) for k in ("answer","answer_status","cited_source_ids","verification_status","verification_metrics","answer_sentences") if k in result}
        if not isinstance(value.get("answer"),str) or not value["answer"].strip() or len(value["answer"])>24000:return
        ids=value.get("cited_source_ids")
        if not isinstance(ids,list) or not ids or not all(isinstance(x,str) and x for x in ids) or len(set(ids))!=len(ids):return
        with self.lock:
            now=self.clock()
            for k in list(self.items):
                if self.items[k][0]<=now:del self.items[k]
            self.items[key]=(now+self.ttl,value);self.items.move_to_end(key)
            while len(self.items)>self.limit:self.items.popitem(last=False)

CACHE=AnswerCache()

def cache_key(state,cap,kwargs):
    if os.getenv("RAG_VERIFIED_ANSWER_CACHE")!="1":return None
    from scripts.personal_postgres import backend
    if not state.get("live") or backend()!="postgres" or os.getenv("RAG_ANSWER_CHAIN")!="lcel" or os.getenv("RAG_COMPACT_ANSWER")!="1":
        return None
    if os.getenv("RAG_GROUNDING_MODE","rules") not in ("rules","extractive"):return None
    return CACHE.key(state,cap,kwargs)

def cached_result(key,prior,sent,cap,stats):
    if key is None:return None
    result=CACHE.get(key)
    if result is None:return None
    # Retrieval and any planner calls remain measured; no final generation call.
    if stats.get("chat_budget"):
        stats={**stats,"chat_budget":{**stats["chat_budget"],"status":"CACHE_NO_GENERATION","actual_chat_tokens":0}}
    return {**result,"usage":{**prior,"llm_calls":prior.get("llm_calls",0),
            "http_requests":{**sent,"llm":sent.get("llm",0)},"input_tokens":0,"output_tokens":0,
            "reasoning_tokens":0,"cached_input_tokens":0,"max_output_tokens":cap,
            "answer_cache_hit":True,"truncated":False,"empty_answer":False,**({"answer_policy":stats} if stats else {})}}

def store_result(key,result):
    if key is not None:
        CACHE.put(key,result)
    result["usage"]["answer_cache_hit"]=False
    return result
