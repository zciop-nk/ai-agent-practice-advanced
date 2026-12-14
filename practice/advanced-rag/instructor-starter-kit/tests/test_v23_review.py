from scripts.pdf_table_review import upstream_label_match
from agentic.retrieval import LocalHashEmbeddings
import hashlib

def test_upstream_table_label_requires_position():
    t={"cells":[{}]*4,"rows":[["a","b"],["Uncommon","c"],["d","e"]]}
    assert upstream_label_match([{"tables":[t]}])
    t["rows"][1]=["c","Uncommon"]
    assert not upstream_label_match([{"tables":[t]}])

def test_hash_embeddings_preserve_nonsecurity_mapping():
    e=LocalHashEmbeddings(256);v=e.embed_query("ab")
    index=int(hashlib.md5(b"ab",usedforsecurity=False).hexdigest()[:8],16)%256
    assert v[index]==1.0 and sum(v)==1.0
