from scripts.neighbor_context import compatible,expand
from scripts.personal_parents import make_parents

def rows():
    a={"id":"a"*64+":1:0","source":"f","page":1,"content":"A"*700+"B"*200}
    b={**a,"id":"a"*64+":1:800","content":"B"*200+"C"*500}
    return a,b

def test_parent_uses_offset_overlap_not_longest_repeated_phrase():
    a,b=rows()
    assert compatible(a,b)
    parents,links=make_parents([a,b])
    assert len(parents)==1 and len(links)==2
    assert parents[0][-1]==a["content"]+b["content"][100:]

def test_parent_rejects_gap_even_if_repeated_phrase_matches():
    a,b=rows()
    a["content"]="A"*600+"B"*150
    assert not compatible(a,b)
    assert make_parents([a,b])==([],[])
    assert expand([a],[b])==[a]

def test_parent_rejects_different_material():
    a,b=rows()
    a["material"]="synthetic"
    b["material"]="real"
    assert not compatible(a,b)
