from scripts.v21_local_acceptance import inspect_pdf
from pathlib import Path
from scripts.eval_v14_pdf_gold import fixture

def test_local_acceptance_invalid_pdf_does_not_call_db(tmp_path):
    path=tmp_path/"bad.pdf";path.write_bytes(b"not pdf")
    result,rows=inspect_pdf(path)
    assert result["code"]!=0 and rows==[] and result["layout"]==[]

def test_local_acceptance_report_has_no_text(tmp_path,monkeypatch):
    import scripts.v21_local_acceptance as m
    from types import SimpleNamespace
    r=SimpleNamespace(sha256="a"*64,status="PASS",code=0,reason="",parser="fixture",page_count=1,rows=[{"id":"a","content":"private text"}],chunk_ids=["a"],parent_manifest={})
    monkeypatch.setattr(m,"prepare",lambda *a,**k:r)
    monkeypatch.setattr(m,"pdf_line_regions",lambda p:[{"page":1,"regions":[]}])
    monkeypatch.setattr(m,"native_ruling_lines",lambda p:{1:[]})
    monkeypatch.setattr(m,"native_image_regions",lambda p:{1:[]})
    result,rows=m.inspect_pdf(tmp_path/"x.pdf")
    assert result["chunks"]==1 and "private" not in str(result) and rows==r.rows
