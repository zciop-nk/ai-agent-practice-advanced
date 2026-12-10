
"""실패 유형별 제한된 재검색. 기존 Harness 예산 및 재계획 횟수 유지."""
from scripts.personal_lexical import exact_terms
from scripts.query_rewrite import rewrite

def can_replan(result):
    if result is None:return True
    if result.get("status")=="EMPTY":return True
    return result.get("status")=="FAILED" and (result.get("error") or {}).get("retryable") is True

def expand_missing_task(task,original):
    # Keep missing task, borrow only explicit identifiers, not unrelated clauses.
    existing=set(exact_terms(task))
    anchors=[x for x in exact_terms(original) if x not in existing]
    result=rewrite(task)
    if not existing and len(anchors)==1 and len(result)+len(anchors[0])+1<=1000:
        return anchors[0]+" "+result
    return result


def should_retry(result,task,original):
    """Do not spend another retrieval on an identical empty query. Retry transient failure once."""
    if not can_replan(result):return False
    if result is None or result.get("status")=="FAILED":return True
    return expand_missing_task(task,original)!=task
