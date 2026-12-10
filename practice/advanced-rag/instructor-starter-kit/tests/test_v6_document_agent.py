
import pytest
from rag_quality_v4.chunking import build_chunks,validate_alignment,coverage_report
from rag_quality_v4.layout import matched_excerpt_regions
from scripts.source_provenance import source_manifest,verify_local_pdf
from agentic.verify import verify
from agentic.chains import AgentAnswer,_parse
from langchain_core.messages import AIMessage

def test_trimmed_offsets_and_coverage():
    text="  첫 문장.\n\n 두번째 문장.   "
    pages=[(1,text)]
    rows,_=build_chunks(pages,"sha","fixture",size=9,overlap=2,strategy="boundary")
    assert all(validate_alignment(r,text) for r in rows)
    assert coverage_report(rows,pages)[0]["coverage"]==1
    assert any(r["content_start"]!=r["start"] for r in rows)

def test_multiline_region_requires_unique_contiguous_match():
    a={"text":"첫 줄","bbox_pdf":[0,90,30,100]}
    b={"text":"둘째 줄","bbox_pdf":[0,70,30,80]}
    assert matched_excerpt_regions("첫 줄 둘째 줄",[a,b])==[a["bbox_pdf"],b["bbox_pdf"]]
    assert matched_excerpt_regions("첫 줄 둘째 줄",[a,b,a,b]) is None
    assert matched_excerpt_regions("첫 줄",[a,b])==[a["bbox_pdf"]]
    assert matched_excerpt_regions("둘째",[a,b]) is None

def test_pdf_hash_change_detected(tmp_path):
    p=tmp_path/"fixture.pdf";p.write_bytes(b"%PDF-1.4 fixture")
    manifest=source_manifest(p,document_id="fixture")
    assert verify_local_pdf(manifest,p)
    p.write_bytes(b"%PDF-1.4 altered")
    assert not verify_local_pdf(manifest,p)

def test_agent_signed_constraint_mismatch():
    cid="a"*64+":1:0"
    answer=AgentAnswer(decision="ANSWER",reason="fixture",answer="합성 교육 자료: 10도 이상 [출처: "+cid+"]",citations=[cid],unanswered=[])
    evidence=[{"id":cid,"text":"-10도 이하","material":"synthetic"}]
    result=verify(answer,evidence)
    assert not result["passed"]
    assert any(v["code"]=="UNSUPPORTED_CONSTRAINT" for v in result["violations"])

def test_agent_truncated_output_not_released():
    parsed=AgentAnswer(decision="ABSTAIN",reason="fixture",answer="",citations=[],unanswered=[])
    with pytest.raises(ValueError,match="incomplete"):
        _parse({"parsed":parsed,"raw":AIMessage(content="",response_metadata={"finish_reason":"length"})})
