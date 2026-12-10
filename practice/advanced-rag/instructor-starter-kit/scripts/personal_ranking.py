"""Optional candidate-only lexical reranking of personal PostgreSQL vector results.
Not full-corpus BM25 or semantic reranking. No new provider call or DB access scope.
"""
from collections import defaultdict
from agentic.retrieval import keyword_terms, bm25_rank, fuse_and_rerank, is_relevant
from scripts.evidence import select_evidence, strip_notice

MODES = ("vector", "candidate_hybrid", "candidate_hybrid_filtered")

def select_personal(rows, queries, mode="vector"):
    if mode not in MODES:
        raise ValueError("Invalid RAG_PERSONAL_RANKING")
    if mode == "vector":
        return select_evidence(rows, n_queries=len(queries))
    groups = defaultdict(list)
    for row in rows:
        groups[row["query_index"]].append(row)
    ranked_rows = []
    for i, query in enumerate(queries):
        ordered = sorted(groups[i], key=lambda r:(r["rank"], str(r["id"])))
        by_id = {}
        for row in ordered:
            by_id.setdefault(row["id"], row)
        terms = keyword_terms(query)
        if not terms:
            # No lexical terms: retain the dense ranking, but never bypass the
            # explicit relevance filter. Coverage is unavailable in this branch.
            ranked_rows.extend(r for r in ordered if mode != "candidate_hybrid_filtered"
                               or is_relevant({"similarity":r.get("similarity")}))
            continue
        vector_rows = [{**row, "channel":"vector"} for row in by_id.values()]
        docs = [{**row,"content":strip_notice(row["content"],row.get("notice"))}
                for row in by_id.values()]
        lexical = [{**row,"channel":"keyword","rank":j,"similarity":None,"keyword_score":score}
                   for j,(score,row) in enumerate(bm25_rank(terms,docs),1)]
        ranked = fuse_and_rerank(vector_rows+lexical,terms,strategy="hybrid")
        if mode == "candidate_hybrid_filtered":
            ranked = [d for d in ranked if is_relevant(d)]
        ranked_rows.extend({**by_id[d["id"]],"rank":j,"query_index":i}
                           for j,d in enumerate(ranked,1))
    return select_evidence(ranked_rows,n_queries=len(queries))
