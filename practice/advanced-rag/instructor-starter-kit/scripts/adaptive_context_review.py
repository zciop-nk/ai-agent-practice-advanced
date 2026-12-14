"""Review-only context budget candidate, single retrieval pass.

Do not treat lexical coverage as proof of answerability. Preserve the baseline
ranked set for numeric, conditional, composite, exact-code and linked queries.
"""
from scripts.answer_budget import classify
from scripts.budget_windows import PROTECTED
from scripts.evidence import strip_notice
from rag_quality_v4.support import UNTRUSTED
from rag_quality_v4.review_candidates import review_terms
from scripts.personal_lexical import count_term

def reduce_context(question,rows):
    if len(rows)<=2:return list(rows),"ALREADY_SMALL"
    if classify(question)!="simple" or PROTECTED.search(question) or UNTRUSTED.search(question):
        return list(rows),"PROTECTED_QUERY"
    anchors=review_terms(question)
    if len(anchors)<2:return list(rows),"INSUFFICIENT_ANCHORS"
    texts=[strip_notice(r["content"],r.get("notice")) for r in rows]
    if any(PROTECTED.search(t) or UNTRUSTED.search(t) for t in texts):
        return list(rows),"PROTECTED_EVIDENCE"
    def covers(text):
        return all(count_term(t,text)>0 for t in anchors)
    if covers(texts[0]) and covers(texts[1]):
        # Only evaluate compression when both leading chunks contain every
        # anchor. Baseline tail remains available to the caller.
        return list(rows[:2]),"TWO_ANCHOR_MATCHES"
    return list(rows),"KEEP_BASELINE"

def vector_gap_review(question,rows,*,gap=.025):
    """Offline-only ranked selection hypothesis. Dense scores, not probabilities."""
    import math
    if not math.isfinite(gap) or not 0<gap<=1:raise ValueError("invalid gap")
    if len(rows)<=2:return list(rows),"ALREADY_SMALL"
    if classify(question)!="simple" or PROTECTED.search(question) or UNTRUSTED.search(question):
        return list(rows),"PROTECTED_QUERY"
    scores=[r.get("similarity") for r in rows]
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in scores):
        return list(rows),"UNKNOWN_SCORE"
    if any(a<b for a,b in zip(scores,scores[1:])):return list(rows),"NOT_DENSE_ORDER"
    if scores[1]-scores[2]>=gap:return list(rows[:2]),"DENSE_GAP"
    return list(rows),"KEEP_BASELINE"
