"""Explicit synthetic-only offline quality endpoint; no DB, provider or write operations."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Literal
from rag_quality_v4.runtime import fixture_rows, catalog, query
from rag_quality_v4.support import UNTRUSTED

router=APIRouter(prefix="/api/quality")
class QualityQuery(BaseModel):
    model_config=ConfigDict(extra="forbid")
    question:str=Field(min_length=1,max_length=1000)
    strategy:Literal["baseline","hybrid"]="hybrid"
    document_ids:list[str]|None=Field(default=None,max_length=20)
    @field_validator("question")
    @classmethod
    def visible(cls,v):
        if not v.strip().strip("\u200b\u200c\u200d\u2060\ufeff").strip():
            raise ValueError("visible question required")
        return v

@router.get("/documents")
def documents():
    return {"mode":"OFFLINE","material":"synthetic","documents":catalog(fixture_rows())}

@router.post("/query")
def run(body:QualityQuery):
    if UNTRUSTED.search(body.question):
        raise HTTPException(400,"Unsupported request")
    rows=fixture_rows()
    if body.document_ids is not None:
        known={d["id"] for d in catalog(rows)}
        if not body.document_ids or not set(body.document_ids)<=known:
            raise HTTPException(422,"Select existing synthetic documents")
        rows=[r for r in rows if (r.get("document_id") or r["source"]) in body.document_ids]
    return query(body.question,rows,strategy=body.strategy,review_candidates=True,review_windows=True)


@router.get("/evaluate")
def evaluate_fixture():
    """Fixed development cases only; no user-supplied corpus, model or paid calls."""
    from rag_quality_v4.quality_eval import evaluate
    return evaluate()

@router.get("/documents/{document_id}")
def document_detail(document_id: str):
    rows=fixture_rows()
    selected=[r for r in rows if (r.get("document_id") or r["source"])==document_id]
    if not selected:
        raise HTTPException(404,"Synthetic document not found")
    return {"mode":"OFFLINE","document":catalog(selected)[0],"chunks":[{k:r.get(k) for k in ("id","source","page","content","material","version")} for r in selected]}

@router.get("/retrieval-evaluate")
def retrieval_evaluation():
    """Fixed synthetic source/page benchmark; no provider or DB."""
    from scripts.eval_v5_retrieval import evaluate
    return {"mode":"OFFLINE",**evaluate()}

@router.get("/combination-evaluate")
def combination_evaluation():
    from scripts.eval_v7_combinations import evaluate
    return evaluate()


@router.get("/answer-evaluate")
def answer_evaluate():
    from scripts.eval_v7_answers import evaluate
    return {"mode":"OFFLINE",**evaluate()}
