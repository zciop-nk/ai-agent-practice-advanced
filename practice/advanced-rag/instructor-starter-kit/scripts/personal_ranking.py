"""Opt-in personal retrieval policies: candidate rerank or independent full-corpus BM25.
Full hybrid uses already-authorized read-only lexical results, not a cross-encoder.
"""
from collections import defaultdict
from agentic.retrieval import fuse_and_rerank, is_relevant
from scripts.personal_lexical import personal_terms, personal_bm25, count_term, exact_terms
import math
from scripts.retrieval_policy import exact_match_required, rerank_candidates, strict_relevance
from scripts.evidence import select_evidence, strip_notice

FULL_MODES = ("full_hybrid", "full_hybrid_filtered")
MODES = ("vector", "candidate_hybrid", "candidate_hybrid_filtered", *FULL_MODES)

def channel_weights(query):
    """Fixed, inspectable hypothesis: emphasize rare codes and legal article references."""
    exact=bool(exact_terms(query))
    return {"vector":0.35,"keyword":0.65} if exact else {"vector":0.60,"keyword":0.40}

def personal_fuse(rows, terms):
    ranked=fuse_and_rerank(rows, [], strategy="hybrid")
    n=len(ranked) or 1
    # Evaluate each term/document pair once, reuse exact same matches for coverage.
    matches=[{t:count_term(t,d["text"])>0 for t in terms} for d in ranked]
    df={t:sum(hit[t] for hit in matches) for t in terms}
    weights={t:math.log(1+(n+1)/(df[t]+1)) for t in terms}
    sharp={t:w if df[t]<=.5*n else 0.0 for t,w in weights.items()}
    if sum(sharp.values())>0:
        weights=sharp
    total=sum(weights.values()) or 1.0
    top=max((d["rrf"] for d in ranked),default=1.0) or 1.0
    for d,hit in zip(ranked,matches):
        d["coverage"]=sum(w for t,w in weights.items() if hit[t])/total
        d["score"]=.5*d["rrf"]/top+.5*d["coverage"]
    return sorted(ranked,key=lambda d:(-d["score"],str(d["id"])))

def rank_full(rows, query, filtered=False):
    terms=personal_terms(query)
    ranked=personal_fuse(rows,terms)
    weights=channel_weights(query)
    # RRF rank fusion only: no incompatible cross-channel raw score comparisons.
    ranked.sort(key=lambda d:(-sum(weights[c]/(60+rk) for c,rk in d["ranks"].items()),str(d["id"])))
    if filtered:
        ranked=[d for d in ranked if is_relevant(d)]
    return ranked


def select_personal(rows, queries, mode="vector", *, k=4, reranker=None, exact_filter=False, strict_filter=False, variants=False, relevance_options=None):
    if mode not in MODES:
        raise ValueError("Invalid RAG_PERSONAL_RANKING")
    if not 1<=k<=8:
        raise ValueError("invalid evidence budget")
    if mode == "vector" and reranker is None and not exact_filter and not strict_filter and not variants:
        return select_evidence(rows, n_queries=len(queries), k=k)
    groups = defaultdict(list)
    for row in rows:
        groups[row["query_index"]].append(row)
    ranked_rows = []
    for i, query in enumerate(queries):
        ordered = sorted(groups[i], key=lambda r:(r["rank"], str(r["id"])))
        if mode in FULL_MODES or mode == "vector":
            ranked=rank_full(ordered,query,filtered=mode.endswith("_filtered")) if mode in FULL_MODES else ordered
            if exact_filter:
                ranked=exact_match_required(ranked,query)
            if strict_filter:
                ranked=strict_relevance(ranked,query,**(relevance_options or {}))
            ranked=rerank_candidates(ranked,query,reranker,final_k=k)
            ranked_rows.extend({**d,"query_index":i,"rank":j} for j,d in enumerate(ranked,1))
            continue
        by_id = {}
        for row in ordered:
            by_id.setdefault(row["id"], row)
        terms = personal_terms(query)
        if not terms:
            # No lexical terms: retain the dense ranking, but never bypass the
            # explicit relevance filter. Coverage is unavailable in this branch.
            ranked=[r for r in ordered if mode != "candidate_hybrid_filtered"
                    or is_relevant({"similarity":r.get("similarity")})]
            if exact_filter:
                ranked=exact_match_required(ranked,query)
            if strict_filter:
                ranked=strict_relevance(ranked,query,**(relevance_options or {}))
            ranked=rerank_candidates(ranked,query,reranker,final_k=k)
            ranked_rows.extend({**d,"query_index":i,"rank":j} for j,d in enumerate(ranked,1))
            continue
        vector_rows = [{**row, "channel":"vector"} for row in by_id.values()]
        docs = [{**row,"content":strip_notice(row["content"],row.get("notice"))}
                for row in by_id.values()]
        lexical = [{**row,"channel":"keyword","rank":j,"similarity":None,"keyword_score":score}
                   for j,(score,row) in enumerate(personal_bm25(terms,docs),1)]
        ranked = personal_fuse(vector_rows+lexical,terms)
        if mode == "candidate_hybrid_filtered":
            ranked = [d for d in ranked if is_relevant(d)]
        ranked=[by_id[d["id"]] for d in ranked]
        if exact_filter:
            ranked=exact_match_required(ranked,query)
        if strict_filter:
            ranked=strict_relevance(ranked,query,**(relevance_options or {}))
        ranked=rerank_candidates(ranked,query,reranker,final_k=k)
        ranked_rows.extend({**d,"rank":j,"query_index":i} for j,d in enumerate(ranked,1))
    if variants:
        # Alternative searches are not independent question parts. Fuse by best
        # rank then number of matching variants; retain source identity.
        fused={}
        for row in ranked_rows:
            key=row["id"]
            previous=fused.get(key)
            if previous is None:
                fused[key]=[row,1]
            else:
                previous[1]+=1
                if row["rank"]<previous[0]["rank"]:
                    previous[0]=row
        ordered=sorted(fused.values(),key=lambda p:(-p[1],p[0]["rank"],str(p[0]["id"])))
        ranked_rows=[{**row,"query_index":0,"rank":i} for i,(row,_) in enumerate(ordered,1)]
        return select_evidence(ranked_rows,n_queries=1,k=k)
    return select_evidence(ranked_rows,n_queries=len(queries),k=k)
