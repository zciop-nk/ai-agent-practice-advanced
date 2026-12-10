import random,re
from rag_quality_v4.chunking import spans,Span

def reference(text,size,overlap):
    groups=[[m.end() for m in re.finditer(p,text)] for p in (r'\n\s*\n',r'[.!?。！？](?=\s|$)',r'\n',r'\s+')]
    result=[];start=0
    while start<len(text):
        end=min(start+size,len(text))
        if end<len(text):
            lower=start+max(overlap+1,size//2)
            for group in groups:
                candidates=[p for p in group if lower<=p<=end]
                if candidates:
                    end=candidates[-1];break
        if text[start:end].strip():result.append(Span(start,end))
        if end==len(text):break
        target=max(start+1,end-overlap)
        if overlap:
            options=[p for p in groups[-1] if target<=p<end]
            if options:target=options[0]
        start=target
    return result

def test_boundary_binary_search_preserves_exact_offsets():
    rng=random.Random(15)
    for _ in range(100):
        text=''.join(rng.choice(('안전','교육. ','\n','\n\n','abc? ','X',' ')) for _ in range(rng.randint(1,500)))
        size=rng.randint(1,90);overlap=rng.randrange(size)
        assert spans(text,size,overlap,boundary=True)==reference(text,size,overlap)
