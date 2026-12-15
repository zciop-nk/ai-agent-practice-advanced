import pytest
from scripts.retrieval_policy import rerank_candidates
from rag_quality_v4.layout import layout_details

def test_small_set_rerank_skip_opt_in(monkeypatch):
    rows=[{"id":"a","content":"one"},{"id":"b","content":"two"}]
    seen=[]
    def score(pairs):
        seen.append(len(pairs))
        return [0,1]
    monkeypatch.setenv("RAG_RERANK_SKIP_SMALL","1")
    assert rerank_candidates(rows,"q",score,final_k=2)==rows
    assert seen==[]
    assert [x["id"] for x in rerank_candidates(rows,"q",score,final_k=1)]==["b","a"]
    assert seen==[2]
    monkeypatch.setenv("RAG_RERANK_SKIP_SMALL","0")
    assert [x["id"] for x in rerank_candidates(rows,"q",score,final_k=2)]==["b","a"]

def test_caption_cannot_attach_to_two_images():
    page={"status":"OK","regions":[{"text":"Figure 1 example","bbox_pdf":[10,30,90,40]}]}
    images=[[0,50,100,100],[0,55,100,105]]
    assert not layout_details(page,[],images)["image_caption_candidates"]
