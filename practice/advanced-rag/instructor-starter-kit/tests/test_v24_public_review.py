from scripts.public_pdf_source import HOST,PREFIX,BLOBS,source_path,fetch_public_pdf
from scripts.pdf_figure_review import candidates
import pytest

def test_exact_pinned_source():
    name="figure_structure.pdf";url="https://"+HOST+PREFIX+name
    assert source_path(url,BLOBS[name])==PREFIX+name
    for other in [url+"?x=1",url.replace("https:","file:"),url.replace(HOST,"example.com"),url.replace(HOST,HOST+"@example.com"),url.replace(name,"../"+name)]:
        with pytest.raises(ValueError):source_path(other,BLOBS[name])
    with pytest.raises(ValueError):source_path(url,"0"*40)

def test_redirect_refused(monkeypatch):
    import scripts.public_pdf_source as m
    class Response:
        status=302
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self,*a):pytest.fail("redirect response must not be read")
    class Connection:
        def __init__(self,host,timeout):assert host==HOST
        def request(self,*args,**kw):pass
        def getresponse(self):return Response()
        def close(self):pass
    monkeypatch.setattr(m,"HTTPSConnection",Connection)
    n="figure_structure.pdf"
    with pytest.raises(ValueError):fetch_public_pdf("https://"+HOST+PREFIX+n,BLOBS[n])

def test_vector_figure_candidate_and_ambiguity():
    regions=[{"text":"Figure 1: Chart","bbox_pdf":[40,190,100,200]}]
    shapes=[{"x0":i*22+10,"x1":i*22+30,"y0":50,"y1":90+i*8,"fill":True,"non_stroking_color":(1,0,0)} for i in range(6)]
    result=candidates(regions,shapes,300)
    assert len(result)==1 and result[0]["bar_count"]==6 and result[0]["review_required"]
    assert not candidates(regions+[{"text":"Figure 2: other","bbox_pdf":[10,220,80,230]}],shapes,300)
    assert not candidates([{"text":"Here is an image","bbox_pdf":[40,190,100,200]}],shapes,300)
