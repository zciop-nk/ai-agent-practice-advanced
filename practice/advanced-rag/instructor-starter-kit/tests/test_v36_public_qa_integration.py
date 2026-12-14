"""Exercise the whole public QA report with local fakes, no model download."""
from scripts import eval_v28_retrieved_qa as qa
from agentic.retrieval import LocalHashEmbeddings

def test_full_evaluation_token_counter_is_separate_from_retrieval_encoder(monkeypatch):
    rows=[
        {"guid":"p1","question":"교육 관리자 업무는?","context":"교육 관리자 업무는 기록 확인이다. 다음 설명이다.","answers":{"text":["기록 확인"]},"is_impossible":False},
        {"guid":"n1","question":"없는 업무는?","context":"다른 설명만 있다.","answers":{"text":[]},"is_impossible":True},
        {"guid":"p2","question":"교육 일정은?","context":"교육 일정은 월요일이다.","answers":{"text":["월요일"]},"is_impossible":False},
    ]
    def holdout(items,**kwargs):
        return [items[2]] if kwargs.get("exclude_contexts") else items[:2]
    monkeypatch.setattr(qa,"document_holdout",holdout)
    def retrieve(backend,embedder,q,mode,k):
        return backend.docs[:k],1,1
    monkeypatch.setattr(qa,"retrieve",retrieve)
    def scorer(q,text):
        target="기록 확인" if "관리자" in q else "월요일"
        if target not in text:return None
        a=text.index(target)
        return {"text":target,"start":a,"end":a+len(target),"margin":12.0}
    counted=[]
    def token_count(text):
        counted.append(text)
        return len(text)//4+1
    report=qa.evaluate(rows,LocalHashEmbeddings(),scorer,token_counter=token_count)
    assert report["positive_cases"]==1 and report["negative_oracle_cases"]==1
    assert report["actual_staged_fresh"]["cases"]==1
    assert report["post_retrieval_windows"]["policies"]["qa320_k1"]["gold"]==1
    assert counted and not report["promotion_allowed"]
