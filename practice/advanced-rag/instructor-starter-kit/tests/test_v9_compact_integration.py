
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from api import index as api
from scripts.compact_answer import CompactAnswer
from scripts.verified_answer_cache import AnswerCache
from scripts import verified_answer_cache
from scripts.eval_v9_prompt import evaluate

def test_compact_sequential_live_and_cache(monkeypatch):
    settings={"RAG_ANSWER_CHAIN":"lcel","RAG_COMPACT_ANSWER":"1","RAG_VERIFIED_ANSWER_CACHE":"1","RAG_DB_BACKEND":"postgres",
              "LIVE_ENABLED":"1","POC_TOKEN":"fixture","CHAT_MODEL":"fixture","LIVE_MAX_REQUESTS":"3","RAG_GROUNDING_MODE":"rules"}
    for k,v in settings.items():monkeypatch.setenv(k,v)
    monkeypatch.setattr(api,"_live_admitted",0)
    monkeypatch.setattr(verified_answer_cache,"CACHE",AnswerCache())
    calls=[];row={"id":"a"*64+":1:0","source":"fixture.pdf","page":1,"content":"안전대를 착용한다."}
    def retrieve(s):
        calls.append("retrieve")
        return {"evidence":[row.copy()],"usage":{"embedding_calls":1,"llm_calls":0}}
    monkeypatch.setattr(api,"retrieve",retrieve)
    class Model:
        def __init__(self,**kw):pass
        def with_structured_output(self,schema,**kw):
            assert schema is CompactAnswer
            def invoke(prompt):
                calls.append("model")
                assert row["id"] not in prompt.messages[1].content
                return {"raw":AIMessage(content="",usage_metadata={"input_tokens":15,"output_tokens":5,"total_tokens":20}),
                        "parsed":{"decision":"ANSWER","sentences":[{"text":"안전대를 착용한다.","sources":["S1"]}]},"parsing_error":None}
            return RunnableLambda(invoke)
    monkeypatch.setattr("langchain_openai.ChatOpenAI",Model)
    client=TestClient(api.app);headers={"Authorization":"Bearer fixture"}
    def post():return client.post("/api/query",json={"question":"안전대 기준","live":True},headers=headers)
    a=post();assert a.status_code==200,a.text
    assert a.json()["cited_source_ids"]==[row["id"]]
    assert a.json()["answer_sentences"][0]["source_ids"]==[row["id"]]
    b=post();assert b.status_code==200,b.text
    assert b.json()["usage"]["answer_cache_hit"] and b.json()["usage"]["llm_calls"]==0
    assert b.json()["answer_sentences"]==a.json()["answer_sentences"]
    row["content"]="안전대를 착용한다. 추가 정보."
    c=post();assert c.status_code==200,c.text
    assert not c.json()["usage"]["answer_cache_hit"]
    assert post().status_code==429
    assert calls==["retrieve","model","retrieve","retrieve","model"]

def test_prompt_serialization_comparison():
    r=evaluate()
    assert r["external_calls"]==0 and r["citation_roundtrip"]
    assert r["serialized_output_bytes_after"]<r["serialized_output_bytes_before"]
