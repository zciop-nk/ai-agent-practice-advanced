"""Chapter 02 LCEL integration; explicitly enabled, no change to the legacy path."""
from __future__ import annotations

from scripts.answer_guard import visible_citations, check_quantities, validate_coverage
from typing import Literal
import os
from pydantic import BaseModel, ConfigDict, model_validator
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

ABSTAIN = "검증된 근거가 없어 답변을 보류합니다."
PROMPT = ChatPromptTemplate.from_messages([("system", "{system}"), ("human", "{payload}")])
CONTRACT = """
응답 구조의 decision은 ANSWER/PARTIAL/ABSTAIN 중 하나다.
ANSWER/PARTIAL은 answer에 근거가 있는 내용만 쓰고 각 사실 뒤에 [출처: id]를 붙인다.
citations에는 사용한 전체 ID만 중복 없이 넣는다. 없는 ID는 만들지 않는다.
인용 표시는 코드, 링크, HTML 안에 넣지 말고 본문에 표시한다.
모든 사실 문장과 표의 데이터 행마다 끝에 인용을 붙인다. 인용 없는 서문/맺음말과 코드 블록은 쓰지 않는다. 필요한 제목은 숫자 없는 Markdown 제목으로 작성한다.
가능하면 한 줄에 사실 문장 하나만 작성하고, 문장이 끝나는 즉시 해당 출처를 붙인 다음 줄바꿈한다.
같은 출처라도 서로 다른 사실 문장 뒤에는 각각 인용을 반복한다. citations 배열에서만 중복을 제거한다.
형식 예시(아래 ID와 문장은 설명용이며 실제 응답에 복사하지 않는다):
금지: 사실 A. 사실 B. [출처: 예시ID]
허용: 사실 A. [출처: 예시ID]\n사실 B. [출처: 예시ID]
실제 답변에서는 제공된 evidence의 전체 id만 사용한다. 불필요한 표, 제목, 서론, 결론은 피하고 근거가 지지하는 사실만 간결하게 답한다.
부호, 이상/이하/미만/초과 및 수치 범위를 원문 그대로 유지한다.
수치와 단위는 바로 뒤의 인용 근거에 실제로 있는 표현만 사용한다. 숫자 없는 제목을 사용한다.
ABSTAIN은 answer를 빈 문자열로, citations를 빈 배열로 반환한다.
"""

class StructuredOutputError(ValueError):
    def __init__(self,raw):
        super().__init__("structured response parsing failed")
        self.raw=raw

class RagAnswer(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    decision: Literal["ANSWER", "PARTIAL", "ABSTAIN"]
    answer: str
    citations: list[str]

    @model_validator(mode="after")
    def consistency(self):
        if self.decision == "ABSTAIN":
            if self.answer.strip() or self.citations:
                raise ValueError("invalid abstention")
        elif not self.answer.strip() or not self.citations:
            raise ValueError("missing answer or citations")
        if len(set(self.citations)) != len(self.citations):
            raise ValueError("duplicate citation")
        return self

def validate_sources(answer: RagAnswer, allowed: set[str]) -> RagAnswer:
    inline = set(visible_citations(answer.answer))
    if not set(answer.citations).issubset(allowed):
        raise ValueError("unknown evidence ID")
    if inline != set(answer.citations):
        raise ValueError("inline citations mismatch")
    if answer.decision != "ABSTAIN":
        validate_coverage(answer.answer)
    return answer

def answer_chain(model, build_messages):
    def build(s):
        messages = build_messages(s)
        return {"system": messages[0][1] + CONTRACT, "payload": messages[1][1]}

    def parse(out):
        raw = out.get("raw")
        if out.get("parsing_error") is not None or out.get("parsed") is None:
            raise StructuredOutputError(raw)
        try:
            ans = RagAnswer.model_validate(out["parsed"])
        except ValueError as exc:
            raise StructuredOutputError(raw) from exc
        return {"parsed": ans, "raw": raw}

    structured = model.with_structured_output(
        RagAnswer, method="json_schema", strict=True, include_raw=True)
    return (RunnableLambda(build) | PROMPT | structured | RunnableLambda(parse)).with_config(
        run_name="chapter02-rag-lcel")

def compact_chain(model,mode,state):
    from scripts.compact_answer import CompactAnswer,compact_messages,decode,region_metrics
    from scripts.lean_answer import LeanAnswer,enabled,messages as lean_messages,decode_lean
    lean=enabled()
    schema=LeanAnswer if lean else CompactAnswer
    messages=(lean_messages if lean else compact_messages)(state,extractive=mode=="extractive")
    metrics=region_metrics(messages,schema)
    metrics["wire_format"]="lean" if lean else "compact"
    def build(_):
        return {"system":messages[0][1],"payload":messages[1][1]}
    def parse(out):
        raw=out.get("raw")
        if out.get("parsing_error") is not None or out.get("parsed") is None:raise StructuredOutputError(raw)
        try:answer=(decode_lean if lean else decode)(out["parsed"],state)
        except ValueError as exc:raise StructuredOutputError(raw) from exc
        return {"parsed":answer,"raw":raw}
    structured=model.with_structured_output(schema,method="json_schema",strict=True,include_raw=True)
    return (RunnableLambda(build)|PROMPT|structured|RunnableLambda(parse)).with_config(run_name="chapter02-rag-lcel-compact"),metrics

def _prepare(model,build_messages):
    mode=os.getenv("RAG_GROUNDING_MODE","rules").strip().lower()
    failure=os.getenv("RAG_GROUNDING_FAILURE","error").strip().lower()
    if mode not in ("rules","extractive","local_nli") or failure not in ("error","abstain"):
        raise ValueError("invalid grounding policy")
    nli=None
    if mode=="local_nli":
        from scripts.local_pair_model import configured_nli
        nli=configured_nli()
    def messages(s):
        built=build_messages(s)
        if mode=="extractive":
            return [(built[0][0],built[0][1]+" 원문 문구를 그대로 발췌하고 문장마다 인용한다. 바꾸어 쓰지 않는다."),*built[1:]]
        return built
    return answer_chain(model,messages),mode,failure,nli

def legacy_prompt_metrics(state,build_messages,mode):
    from scripts.compact_answer import region_metrics
    messages=build_messages(state)
    system=messages[0][1]
    if mode=="extractive":system+=" 원문 문구를 그대로 발췌하고 문장마다 인용한다. 바꾸어 쓰지 않는다."
    return region_metrics([(messages[0][0],system+CONTRACT),messages[1]],RagAnswer)

def _parse_failure(exc,failure):
    if failure!="abstain" and os.getenv("RAG_EXTRACTIVE_RECOVERY")!="1":raise exc
    if exc.raw is None:raise exc
    return {"parsed":RagAnswer(decision="ABSTAIN",answer="",citations=[]),"raw":exc.raw}

def invoke(model,state,build_messages):
    """동기 실행은 기존 계약과 호출 수를 유지한다."""
    if not state.get("evidence"):
        return {"answer":ABSTAIN,"cited_source_ids":[],"answer_status":"ABSTAIN","raw":None}
    chain,mode,failure,nli=_prepare(model,build_messages) if os.getenv("RAG_COMPACT_ANSWER")!="1" else _compact_prepare(model,state)
    metrics=None
    if isinstance(chain,tuple):chain,metrics=chain
    elif os.getenv("RAG_PROFILE_PROMPT")=="1":metrics=legacy_prompt_metrics(state,build_messages,mode)
    recovery=None
    try:result=chain.invoke(state)
    except StructuredOutputError as exc:
        result=_parse_failure(exc,failure);recovery="PARSE_REJECTED"
    out=_finish(result,state,mode,failure,nli,recovery)
    if metrics is not None:out["prompt_metrics"]=metrics
    if os.getenv("RAG_COMPACT_ANSWER")=="1" and out.get("verification_status")=="PASSED" and not out.get("recovery_status"):
        from scripts.compact_answer import rendered_sentences
        out["answer_sentences"]=rendered_sentences(out["answer"])
    return out

async def ainvoke(model,state,build_messages):
    """비동기 모델 요청은 연결 중단 시 로컬 await를 취소할 수 있다."""
    import asyncio
    if not state.get("evidence"):
        return {"answer":ABSTAIN,"cited_source_ids":[],"answer_status":"ABSTAIN","raw":None}
    if os.getenv("RAG_COMPACT_ANSWER")=="1":
        chain,mode,failure,nli=await asyncio.to_thread(_compact_prepare,model,state)
    else:chain,mode,failure,nli=await asyncio.to_thread(_prepare,model,build_messages)
    metrics=None
    if isinstance(chain,tuple):chain,metrics=chain
    elif os.getenv("RAG_PROFILE_PROMPT")=="1":metrics=legacy_prompt_metrics(state,build_messages,mode)
    recovery=None
    try:result=await chain.ainvoke(state)
    except StructuredOutputError as exc:
        result=_parse_failure(exc,failure);recovery="PARSE_REJECTED"
    out=await asyncio.to_thread(_finish,result,state,mode,failure,nli,recovery)
    if metrics is not None:out["prompt_metrics"]=metrics
    if os.getenv("RAG_COMPACT_ANSWER")=="1" and out.get("verification_status")=="PASSED" and not out.get("recovery_status"):
        from scripts.compact_answer import rendered_sentences
        out["answer_sentences"]=rendered_sentences(out["answer"])
    return out

def _compact_prepare(model,state):
    mode=os.getenv("RAG_GROUNDING_MODE","rules").strip().lower()
    failure=os.getenv("RAG_GROUNDING_FAILURE","error").strip().lower()
    if mode not in ("rules","extractive","local_nli") or failure not in ("error","abstain"):raise ValueError("invalid grounding policy")
    nli=None
    if mode=="local_nli":
        from scripts.local_pair_model import configured_nli
        nli=configured_nli()
    chain,metrics=compact_chain(model,mode,state)
    return (chain,metrics),mode,failure,nli

def _verify_answer(answer,state,mode,nli,*,recovered=False):
    answer=validate_sources(answer,{str(e["id"]) for e in state["evidence"]})
    metrics={}
    if answer.decision!="ABSTAIN":
        check_quantities(answer.answer,state["evidence"])
        if recovered or mode=="extractive":
            from scripts.grounding_policy import check_extractive
            check_extractive(answer.answer,state["evidence"])
        if mode=="local_nli":
            from scripts.grounding_policy import check_nli
            metrics=check_nli(answer.answer,state.get("verification_evidence",state["evidence"]),nli)
    return answer,metrics

def _recover_answer(state,mode,nli):
    if os.getenv("RAG_EXTRACTIVE_RECOVERY")!="1":return None
    from scripts.extractive_recovery import recover
    candidate=recover(state)
    if not candidate:return None
    try:
        return _verify_answer(RagAnswer.model_validate(candidate),state,mode,nli,recovered=True)
    except ValueError:
        return None

def _finish(result,state,mode,failure,nli,recovery):
    verification_metrics={}
    try:
        answer,verification_metrics=_verify_answer(result["parsed"],state,mode,nli)
    except ValueError:
        if failure!="abstain":raise
        # Rejected generated claims are never reused. Independently attempt the
        # same explicitly enabled verbatim recovery as for a model abstention.
        recovered=_recover_answer(state,mode,nli)
        if recovered is None:
            return {"answer":ABSTAIN,"cited_source_ids":[],"answer_status":"ABSTAIN",
                    "verification_status":"REJECTED","raw":result["raw"]}
        answer,verification_metrics=recovered
        recovery="EXTRACTIVE_CANDIDATE"
    else:
        if answer.decision=="ABSTAIN":
            recovered=_recover_answer(state,mode,nli)
            if recovered is not None:
                answer,verification_metrics=recovered
                recovery="EXTRACTIVE_CANDIDATE"
    return {"answer":ABSTAIN if answer.decision=="ABSTAIN" else answer.answer,
            "cited_source_ids":answer.citations,"answer_status":answer.decision,
            "verification_status":"NOT_APPLICABLE" if answer.decision=="ABSTAIN" else "PASSED",
            "verification_metrics":verification_metrics,
            **({"recovery_status":recovery} if recovery else {}),
            "raw":result["raw"]}
