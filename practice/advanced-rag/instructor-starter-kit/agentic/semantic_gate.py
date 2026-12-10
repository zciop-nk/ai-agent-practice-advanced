
"""Agent 의미 검증: 기존 규칙 통과 후에만 선택적으로 실행한다."""
from scripts.answer_guard import validate_coverage
from scripts.grounding_policy import check_nli

def apply_semantic_gate(answer,evidence,result,scorer):
    if not result["passed"] or answer.decision=="ABSTAIN":
        return result
    try:
        validate_coverage(answer.answer)
        metrics=check_nli(answer.answer,evidence,scorer)
    except ValueError:
        return {**result,"passed":False,"semantic_status":"REJECTED",
                "violations":[*result["violations"],{"code":"SEMANTIC_GROUNDING_REJECTED","detail":"인용 문장과 근거의 의미 일치 확인 필요"}],
                "feedback":[*result["feedback"],"SEMANTIC_GROUNDING_REJECTED: 인용 근거가 지지하는 문장만 작성한다."]}
    return {**result,"semantic_status":"PASSED","semantic_metrics":metrics}
