import pytest
from unittest.mock import Mock
from scripts.personal_postgres import verify_connection
from scripts.personal_embedding_cache import EmbeddingCache

ROLE="ax2_test_user"
GOOD=(ROLE,ROLE,True,True,True,True,True)
VECTOR=[1.0]+[0.0]*1535

def test_fast_preflight_one_query(monkeypatch):
    monkeypatch.setenv("RAG_PERSONAL_FAST_PREFLIGHT","1")
    cur=Mock()
    cur.fetchone.return_value=GOOD
    verify_connection(cur,"ax2_test")
    assert cur.execute.call_count==1

@pytest.mark.parametrize("row",[None,("other",*GOOD[1:]),(ROLE,"other",*GOOD[2:]),
    (ROLE,ROLE,False,True,True,True,True),
    (ROLE,ROLE,True,False,True,True,True),
    (ROLE,ROLE,True,True,False,True,True),
    (ROLE,ROLE,True,True,True,False,True),
    (ROLE,ROLE,True,True,True,True,False)])
def test_fast_preflight_refuses_every_security_failure(monkeypatch,row):
    monkeypatch.setenv("RAG_PERSONAL_FAST_PREFLIGHT","1")
    cur=Mock()
    cur.fetchone.return_value=row
    with pytest.raises(ValueError):
        verify_connection(cur,"ax2_test")

def test_cache_partition_expiry_and_copy():
    now=[0]
    c=EmbeddingCache(limit=2,ttl=10,clock=lambda:now[0])
    fetch=Mock(return_value=[VECTOR])
    assert c.resolve(["question"],("alice",),fetch)[1:]==(0,1)
    values,hits,calls=c.resolve(["question"],("alice",),fetch)
    assert (hits,calls)==(1,0)
    values[0][0]=9
    assert c.get(("alice",),"question")[0]==1
    assert c.get(("bob",),"question") is None
    now[0]=10
    assert c.get(("alice",),"question") is None
    assert fetch.call_count==1

def test_cache_invalid_batch_never_stored():
    c=EmbeddingCache()
    with pytest.raises(ValueError):
        c.resolve(["a","b"],("alice",),lambda qs:[VECTOR,[0.0]*1536])
    assert c.get(("alice",),"a") is None
    assert c.get(("alice",),"b") is None

def test_cache_bounded_lru_and_batch_misses():
    c=EmbeddingCache(limit=2)
    c.put(("a",),"first",VECTOR)
    fetch=Mock(return_value=[VECTOR])
    result,hits,calls=c.resolve(["first","second","second"],("a",),fetch)
    assert (hits,calls)==(1,1)
    assert len(result)==3
    fetch.assert_called_once_with(["second"])
    c.put(("a",),"third",VECTOR)
    assert c.get(("a",),"first") is None
