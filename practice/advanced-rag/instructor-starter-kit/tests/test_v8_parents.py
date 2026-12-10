
from scripts.personal_parents import make_parents
from scripts.neighbor_context import expand

def test_parent_identity_and_no_cross_document_join():
    sha="a"*64
    a={"id":sha+":1:0","source":"f","page":1,"content":"a"*800+"b"*200}
    b={"id":sha+":1:800","source":"f","page":1,"content":"b"*200+"c"*600}
    p,l=make_parents([a,b])
    assert len(p)==1 and p[0][-1]==a["content"]+"c"*600
    assert {x[1] for x in l}=={a["id"],b["id"]}
    assert make_parents([a,{**b,"source":"other"}])==([],[])
    assert expand([a],[b])[-1]["id"]==b["id"]
