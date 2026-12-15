"""명시적으로 선택한 이전 사용자 질문만 사용한다. 이전 모델 답변은 받지 않는다."""
import re
from rag_quality_v4.support import UNTRUSTED
from scripts.personal_lexical import exact_terms

def contextual_question(question,previous):
    if not previous:return question
    if UNTRUSTED.search(previous) or UNTRUSTED.search(question):
        raise ValueError("unsupported context")
    previous=re.sub(r"\s+"," ",previous).strip().rstrip("?!？.")
    question=question.strip()
    result=previous+" "+question
    if not previous or len(previous)>400 or len(result)>1000:
        raise ValueError("context exceeds request budget")
    # A new explicit identifier supersedes unrelated identifiers in prior user text.
    current,prior=set(exact_terms(question)),set(exact_terms(previous))
    return question if current and prior and not prior.issubset(current) and not re.search(r"비교|차이|둘 다|두 가지|앞(?:서|의)|이전|그것|그 조건",question) else result

def query_state(body):
    state={"question":body.question,"live":body.live}
    previous=getattr(body,"previous_question",None)
    if previous:
        search=contextual_question(body.question,previous)
        if search!=body.question:
            state["previous_question"]=previous
            state["search_question"]=search
    return state
