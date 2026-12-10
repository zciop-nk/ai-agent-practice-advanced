
import hashlib
import pytest
from rag_quality_v4.chunking import build_chunks,expand_context,coverage_report
from rag_quality_v4.layout import native_ruling_lines
from scripts.local_pdf_highlight import write_highlights

def test_bounded_parent_strategy_is_reachable():
    text="가나다 라마바. "*300
    rows,parents=build_chunks([(1,text)],"sha","fixture",size=100,overlap=20,strategy="bounded_parent")
    assert len(parents)>1
    assert coverage_report(rows,[(1,text)])[0]["coverage"]==1
    got=expand_context(rows[:2],rows,parents,max_chars=250)
    assert got and sum(len(x["content"]) for x in got)<=250

def test_native_lines_and_copy_highlight(tmp_path):
    from pypdf import PdfWriter,PdfReader
    from pypdf.generic import DecodedStreamObject,NameObject
    writer=PdfWriter()
    page=writer.add_blank_page(200,200)
    stream=DecodedStreamObject()
    stream.set_data(b"10 100 m 180 100 l S 90 10 m 90 180 l S")
    page[NameObject("/Contents")]=writer._add_object(stream)
    pdf=tmp_path/"source.pdf"
    writer.write(pdf)
    before=pdf.read_bytes()
    digest=hashlib.sha256(before).hexdigest()
    assert native_ruling_lines(pdf)[1]==[[10.,100.,180.,100.],[90.,10.,90.,180.]]
    out=tmp_path/"marked.pdf"
    assert write_highlights(pdf,out,digest,[{"page":1,"boxes":[[10,20,40,30]]}])==1
    assert len(PdfReader(out).pages[0]["/Annots"])==1
    assert pdf.read_bytes()==before
    with pytest.raises(ValueError):
        write_highlights(pdf,out,digest,[])
