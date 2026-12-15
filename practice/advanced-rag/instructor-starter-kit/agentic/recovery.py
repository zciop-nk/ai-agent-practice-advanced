
"""실패 유형별 제한된 재검색. 기존 Harness 예산 및 재계획 횟수 유지."""
from scripts.personal_lexical import exact_terms
from rag_quality_v4.planning import plan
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
    # Borrow a single identifier only for a single original clause. In a composite
    # question it may belong to a different task entirely.
    if not existing and len(anchors)==1 and len(plan(original))==1 and len(result)+len(anchors[0])+1<=1000:
        return anchors[0]+" "+result
    return result


def should_retry(result,task,original):
    """Do not spend another retrieval on an identical empty query. Retry transient failure once."""
    if not can_replan(result):return False
    if result is None or result.get("status")=="FAILED":return True
    return expand_missing_task(task,original)!=task


def missing_original_queries(plan_rows,part_results):
    """A successful retry supersedes only its own failed task, never another part."""
    latest={r["task_id"]:r for r in part_results}
    missing=[]
    for task in plan_rows:
        if task.get("replan_of"):continue
        base=latest.get(task["id"])
        retry=latest.get(task["id"]+"-r")
        if not any(r and r.get("status")=="OK" for r in (base,retry)):
            missing.append(task["query"])
    return list(dict.fromkeys(missing))
