"""Bounded, opt-in retrieval policy; no network, no learned calibration."""
from scripts.personal_lexical import exact_terms, count_term, TERM
from scripts.evidence import strip_notice
import math
import os

def evidence_budget(queries, adaptive=False, *, question_policy=False):
    if not queries or len(queries)>3:
        raise ValueError("invalid query count")
    if question_policy:
        from scripts.answer_budget import policy
        return max(6 if len(queries)>1 else 2,policy(queries[0],4000)["final_k"])
    if not adaptive:
        return 4
    if len(queries)>1:
        return 6
    if exact_terms(queries[0]):
        return 2
    return 4

def exact_match_required(rows,query):
    terms=exact_terms(query)
    if not terms:
        return rows
    valid=[t for t in terms if len(t)<=100 and TERM.fullmatch(t)]
    if len(valid)!=len(terms):
        return []
    return [r for r in rows if all(count_term(t,strip_notice(r.get("content") or "",r.get("notice")))>0
                                    for t in valid)]

def rerank_candidates(rows, query, scorer, limit=16, *, final_k=None):
    """Use a cross-encoder scorer on bounded query/document pairs, not embedding similarity.
    Scores determine order only; never assert calibrated relevance or override filters.
    """
    if not 1<=limit<=16:
        raise ValueError("invalid rerank limit")
    if scorer is None or not rows:
        return rows
    if os.getenv("RAG_RERANK_SKIP_SMALL")=="1" and final_k is not None and len(rows)<=final_k:
        return rows  # Candidate set unchanged; ordering and answer quality still require comparison.
    first=rows[:limit]
    pairs=[(query,strip_notice(r["content"],r.get("notice"))[:4000]) for r in first]
    scores=list(scorer(pairs))
    if len(scores)!=len(first) or not all(math.isfinite(float(s)) for s in scores):
        raise ValueError("invalid reranker scores")
    ranked=sorted(zip(first,scores,range(len(first))),key=lambda x:(-float(x[1]),x[2]))
    return [r for r,_,_ in ranked]+rows[limit:]

def context_budget(rows, max_chars=12000):
    """Keep whole chunks in ranked order. No silent text truncation or citation changes."""
    if not 1<=max_chars<=24000:
        raise ValueError("invalid context budget")
    selected=[]
    remaining=max_chars
    for row in rows:
        size=len(row["content"])
        if size<=remaining:
            selected.append(row)
            remaining-=size
    return selected

def strict_relevance(rows, query, *, min_terms=2, min_similarity=.55):
    """Experimental two-stage gate: exact identifiers, then lexical/dense agreement.
    Scores are heuristic, not calibrated probability. No question-topic blacklist.
    """
    from scripts.personal_lexical import personal_terms
    if not 1<=min_terms<=4 or not 0<=min_similarity<=1:
        raise ValueError("invalid relevance threshold")
    terms=personal_terms(query)
    ids=exact_terms(query)
    rows=exact_match_required(rows,query) if ids else rows
    selected=[]
    for row in rows:
        text=strip_notice(row.get("content") or "",row.get("notice"))
        matched=sum(count_term(t,text)>0 for t in terms)
        sim=row.get("similarity")
        dense=type(sim) in (int,float) and math.isfinite(sim) and sim>=min_similarity
        if ids or (terms and matched>=min(min_terms,len(terms))) or (dense and matched>=1):
            selected.append(row)
    return selected

def configured_relevance(environ):
    """검증된 운영 정책은 명시적 설정으로만 변경한다."""
    terms=int(environ.get("RAG_PERSONAL_MIN_TERMS","2"))
    similarity=float(environ.get("RAG_PERSONAL_MIN_SIMILARITY",".55"))
    if not 1<=terms<=4 or not math.isfinite(similarity) or not 0<=similarity<=1:
        raise ValueError("invalid relevance configuration")
    return {"min_terms":terms,"min_similarity":similarity}
