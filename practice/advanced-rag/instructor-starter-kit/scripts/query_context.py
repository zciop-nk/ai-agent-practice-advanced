"""명시적으로 선택한 이전 사용자 질문만 사용한다. 이전 모델 답변은 받지 않는다."""
import re
from rag_quality_v4.support import UNTRUSTED

def contextual_question(question,previous):
    if not previous:return question
    if UNTRUSTED.search(previous) or UNTRUSTED.search(question):
        raise ValueError("unsupported context")
    previous=re.sub(r"\s+"," ",previous).strip().rstrip("?!？.")
    question=question.strip()
    result=previous+" "+question
    if not previous or len(previous)>400 or len(result)>1000:
        raise ValueError("context exceeds request budget")
    return result

def query_state(body):
    state={"question":body.question,"live":body.live}
    previous=getattr(body,"previous_question",None)
    if previous:
        state["previous_question"]=previous
        state["search_question"]=contextual_question(body.question,previous)
    return state
