"""Bounded, opt-in retrieval policy; no network, no learned calibration."""
from scripts.personal_lexical import exact_terms, count_term, TERM
from scripts.evidence import strip_notice
import math

def evidence_budget(queries, adaptive=False):
    if not queries or len(queries)>3:
        raise ValueError("invalid query count")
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
    return [r for r in rows if any(count_term(t,strip_notice(r.get("content") or "",r.get("notice")))>0
                                    for t in valid)]

def rerank_candidates(rows, query, scorer, limit=16):
    """Use a cross-encoder scorer on bounded query/document pairs, not embedding similarity.
    Scores determine order only; never assert calibrated relevance or override filters.
    """
    if not 1<=limit<=16:
        raise ValueError("invalid rerank limit")
    if scorer is None or not rows:
        return rows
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
