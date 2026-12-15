from scripts.eval_v14_mrc_span import best_span
from scripts.eval_v28_retrieved_qa import best_candidate
from scripts.pdf_figure_review import review_document
from scripts.pdf_visual_labels import quarantine,candidate_counts
import pytest

def test_punctuation_only_span_does_not_abort_model_eval():
    # Higher logit punctuation should not displace a usable original span.
    out=best_span(".서울",[(0,0),(0,1),(1,3)],[None,1,1],[0,9,5],[0,9,5],0,max_tokens=1)
    assert out["text"]=="서울" and out["start"]==1
    assert best_span(".",[(0,0),(0,1)],[None,1],[0,9],[0,9],0) is None

def test_qa_candidate_cache_is_question_scoped_and_rank_prior():
    rows=[{"id":"a","source":"a","content":"서울"},{"id":"b","source":"b","content":"부산"}]
    calls=[]
    def score(q,t):
        calls.append(q)
        return {"text":t,"start":0,"end":len(t),"margin":12 if t=="서울" else 13}
    cache={}
    assert best_candidate("q1",rows,score,cache)["source"]=="b"
    assert best_candidate("q1",rows,score,cache,rank_penalty=2)["source"]=="a"
    best_candidate("q2",rows,score,cache)
    assert calls==["q1","q1","q2","q2"]
    assert best_candidate("q3",[{"id":"x","source":"a","content":"."}],score,cache) is None
    with pytest.raises(ValueError,match="invalid local QA span"):
        best_candidate("q4",rows,lambda q,t:{"text":"wrong","start":0,"end":len(t),"margin":10},{})

def test_multi_page_quarantine_does_not_promote_unreviewed_page():
    p=[{"page":i,"tables":[{"bbox_top_origin":[0,0,100,100],"cells":[{}]}]} for i in (1,2)]
    quarantine(p,[],100,page_number=2)
    counts=candidate_counts(p)
    assert counts["candidate_table_count"]==1 and counts["unclassified_count"]==1

def test_review_document_page_scope(tmp_path,monkeypatch):
    import sys
    from types import SimpleNamespace
    path=tmp_path/"fixture.pdf";path.write_bytes(b"%PDF-")
    class Doc:
        pages=[SimpleNamespace(rotation=r,height=300,width=200,bbox=(0,0,200,300),rects=[],curves=[]) for r in (0,90)]
        def __enter__(self):return self
        def __exit__(self,*args):pass
    monkeypatch.setitem(sys.modules,"pdfplumber",SimpleNamespace(open=lambda p:Doc()))
    pages=[{"page":i,"status":"OK","page_bbox_pdf":[0,0,200,300],"regions":[]} for i in (1,2)]
    report=review_document(path,pages)
    assert [p["status"] for p in report]==["REVIEW_ONLY","GEOMETRY_UNAVAILABLE"]
    with pytest.raises(ValueError):review_document(path,pages[:1])
