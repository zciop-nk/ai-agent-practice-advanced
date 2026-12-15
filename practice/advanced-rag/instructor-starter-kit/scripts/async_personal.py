
"""선택형 개인 DB 비동기 유료 호출. DB·로컬 모델은 동기 읽기 전용 스레드."""
import asyncio
import os
from time import perf_counter
import httpx

def validate_configuration():
    from scripts.personal_postgres import backend,validate_mode
    if backend()!="postgres" or os.getenv("RAG_LIVE_ASYNC_CHAT")!="1":
        raise ValueError("personal asynchronous chat required")
    validate_mode()
    # Avoid losing cache single-flight or holding a transaction across await.
    if any(os.getenv(k)=="1" for k in ("RAG_PERSONAL_REUSE_CONNECTION","RAG_PERSONAL_EMBED_CACHE")):
        raise ValueError("async path currently incompatible with cache or connection reuse")

def client(counts,name,timeout):
    counts[name]=0
    async def count(request):counts[name]+=1
    return httpx.AsyncClient(timeout=httpx.Timeout(timeout),transport=httpx.AsyncHTTPTransport(retries=0),event_hooks={"request":[count]})

async def fetch_embeddings(queries):
    from langchain_openai import OpenAIEmbeddings
    sent={}
    t=perf_counter()
    async with client(sent,"embedding",15) as http:
        model=OpenAIEmbeddings(model="text-embedding-3-small",request_timeout=15,max_retries=0,check_embedding_ctx_length=False,http_async_client=http)
        vectors=await model.aembed_documents(queries)
    return queries,vectors,round((perf_counter()-t)*1000,2),sent

async def once(s,followup=False):
    from scripts import personal_postgres as pg
    from scripts.query_rewrite import build_queries
    from api.index import _retrieve_personal_once
    # A separate verified preflight precedes all paid requests. Read path rechecks access.
    await asyncio.to_thread(pg.preflight)
    queries,_=build_queries(s["question"],not followup and os.getenv("RAG_PERSONAL_QUERY_REWRITE")=="1")
    supplied=await fetch_embeddings(queries)
    return await asyncio.to_thread(_retrieve_personal_once,s,followup=followup,supplied_embedding=supplied)

async def plan(s,first):
    from langchain_openai import ChatOpenAI
    from scripts.semantic_hop import apropose
    sent=dict(first["usage"].get("http_requests") or {})
    async with client(sent,"hop_planner",20) as http:
        model=ChatOpenAI(model=os.environ["CHAT_MODEL"],timeout=20,max_retries=0,max_tokens=500,http_async_client=http)
        link,usage=await apropose(model,s["question"],first["evidence"])
    first["usage"].update(http_requests=sent,llm_calls=first["usage"].get("llm_calls",0)+1,
        planner_input_tokens=usage.get("input_tokens"),planner_output_tokens=usage.get("output_tokens"))
    return link

async def async_retrieve(s):
    if not s["live"]:return {"evidence":[]}
    validate_configuration()
    from scripts.total_chat_budget import validate as validate_chat_budget
    validate_chat_budget()
    from scripts.multihop import bridge_status,aggregate,withhold_incomplete_link,target_candidates
    from scripts.semantic_hop import requested
    from api.index import enrich_personal_context
    s={**s,"question":s.get("search_question",s["question"])}
    first=await once(s)
    status,link=bridge_status(s["question"],first["evidence"]) if os.getenv("RAG_PERSONAL_MULTIHOP")=="1" else ("NOT_REQUESTED",None)
    if not link and status=="NOT_REQUESTED" and os.getenv("RAG_PERSONAL_SEMANTIC_HOP")=="1" and first["evidence"] and requested(s["question"]):
        link=await plan(s,first)
        if not link:first["usage"]["retrieval"]["hop_status"]="SEMANTIC_PLAN_STOPPED"
    result=first
    if link:
        max_chars=12000 if os.getenv("RAG_PERSONAL_CONTEXT_BUDGET")=="1" else None
        if target_candidates(first["evidence"],[],link):
            result=aggregate(first,{"evidence":[],"usage":{}},link,max_chars=max_chars)
            if result["usage"]["retrieval"]["hop_status"]=="COMPLETE":
                result["usage"]["retrieval"].update(hop_count=1,reused_linked_evidence=True)
            else:result=aggregate(first,await once({**s,"question":link["query"]},True),link,max_chars=max_chars)
        else:result=aggregate(first,await once({**s,"question":link["query"]},True),link,max_chars=max_chars)
    elif status!="NOT_REQUESTED":
        result=withhold_incomplete_link(first,status)
    result["usage"]["retrieval"]["async_provider"]=True
    return await asyncio.to_thread(enrich_personal_context,result)
