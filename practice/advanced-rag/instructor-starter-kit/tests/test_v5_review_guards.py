import pytest
from unittest.mock import Mock
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from langchain_core.messages import AIMessage
from api import index
from api.rag_lcel import RagAnswer, validate_sources
from scripts.answer_guard import check_quantities
from scripts.personal_ranking import select_personal
from scripts.personal_embedding_cache import EmbeddingCache

CID="fixture:1:0"
V=[1.0]+[0.0]*1535
C=f"[출처: {CID}]"
E=[{"id":CID,"content":"안전대 8개, 죔줄 2m, 30분."}]

@pytest.mark.parametrize("text", [
    "\x60"+C+"\x60", "\x60\x60\x60\n"+C+"\n\x60\x60\x60",
    "~~~\n"+C, "    "+C, "\\"+C, C+"(https://example.com)",
    C+": https://example.com",
])
def test_hidden_citation_rejected(text):
    answer=RagAnswer(decision="ANSWER",answer=text,citations=[CID])
    with pytest.raises(ValueError):
        validate_sources(answer,{CID})

def test_visible_citation_and_supported_quantities():
    text="1. **안전대 8개** "+C+"\n2. 죔줄 2m "+C
    validate_sources(RagAnswer(decision="ANSWER",answer=text,citations=[CID]),{CID})
    check_quantities(text,E)

@pytest.mark.parametrize("text",["9개 "+C,"2톤 "+C,"8개 "+C+" 99개"])
def test_quantity_mismatch(text):
    with pytest.raises(ValueError):
        check_quantities(text,E)

def test_quantity_checks_adjacent_source_not_global():
    evidence=E+[{"id":"other","content":"99개"}]
    with pytest.raises(ValueError):
        check_quantities("99개 "+C+" 99개 [출처: other]",evidence)

def test_no_terms_filtered_respects_similarity():
    rows=[{"id":"weak","rank":1,"query_index":0,"source":"a.pdf","page":1,
           "content":"unrelated","similarity":.01},
          {"id":"strong","rank":2,"query_index":0,"source":"b.pdf","page":1,
           "content":"related","similarity":.99}]
    assert [x["id"] for x in select_personal(rows,["?"],"candidate_hybrid_filtered")]==["strong"]
    assert len(select_personal(rows,["?"],"candidate_hybrid"))==2

@pytest.mark.parametrize("msg",[AIMessage(content=""),
    AIMessage(content="partial",response_metadata={"finish_reason":"length"})])
def test_legacy_incomplete_not_success(monkeypatch,msg):
    monkeypatch.setenv("RAG_ANSWER_CHAIN","legacy")
    monkeypatch.setenv("CHAT_MODEL","fixture")
    factory=Mock()
    factory.return_value.invoke.return_value=msg
    monkeypatch.setattr("langchain_openai.ChatOpenAI",factory)
    monkeypatch.setattr(index,"counted_client",Mock())
    # The fake context manager is only used to isolate the provider.
    from contextlib import nullcontext
    monkeypatch.setattr(index,"counted_client",lambda *a,**k:nullcontext(None))
    with pytest.raises(ValueError,match="Incomplete model answer"):
        index.specialist({"live":True,"question":"test","route":"prevention","evidence":E})

def test_singleflight_concurrent_identical_miss():
    cache=EmbeddingCache()
    entered=Event()
    release=Event()
    def fetch(q):
        entered.set()
        assert release.wait(5)
        return [V]
    provider=Mock(side_effect=fetch)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(cache.resolve,["q"],("scope",),provider)
        assert entered.wait(5)
        b=pool.submit(cache.resolve,["q"],("scope",),provider)
        release.set()
        results=[a.result(timeout=5),b.result(timeout=5)]
    assert provider.call_count==1
    assert sorted(x[2] for x in results)==[0,1]

def test_cache_failed_owner_releases_key():
    cache=EmbeddingCache()
    with pytest.raises(RuntimeError):
        cache.resolve(["q"],("scope",),Mock(side_effect=RuntimeError))
    assert cache.resolve(["q"],("scope",),Mock(return_value=[V]))[2]==1

def test_connection_cap_fails_without_opening(monkeypatch):
    from threading import BoundedSemaphore
    slots=BoundedSemaphore(1)
    monkeypatch.setattr(index,"_personal_reuse_slots",slots)
    assert slots.acquire()
    pg=Mock()
    try:
        with pytest.raises(ValueError,match="capacity"):
            with index.bounded_personal_connection(pg):
                pass
        pg.connection.assert_not_called()
    finally:
        slots.release()

def test_adjacent_multiple_citations_are_not_markdown_links():
    other="fixture:2:0"
    text="8개, 2m "+C+" [출처: "+other+"]"
    evidence=[{"id":CID,"content":"8개"},{"id":other,"content":"2m"}]
    validate_sources(RagAnswer(decision="ANSWER",answer=text,citations=[CID,other]),{CID,other})
    check_quantities(text,evidence)

def test_hidden_html_or_nested_link_citations():
    for text in ["<div>\n"+C+"\n</div>","[label "+C+"](https://example.com)",
                 C+"[reference]"]:
        with pytest.raises(ValueError):
            validate_sources(RagAnswer(decision="ANSWER",answer=text,citations=[CID]),{CID})

def test_legal_reference_must_exist_in_adjacent_evidence():
    with pytest.raises(ValueError,match="legal reference"):
        check_quantities("산업안전보건법 "+C,E)
