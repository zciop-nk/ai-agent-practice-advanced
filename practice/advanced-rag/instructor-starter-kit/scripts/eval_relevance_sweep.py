
"""Compare a small fixed threshold grid; no automatic threshold selection."""
import json
from scripts.eval_v5_retrieval import evaluate

def sweep(rows=None,cases=None):
    result=[]
    for terms in (1,2,3):
        for similarity in (.45,.55,.65):
            opts={"min_terms":terms,"min_similarity":similarity}
            report=evaluate(rows,cases,experimental=True,relevance_options=opts)
            name="full_hybrid_strict_rewrite"
            candidate=report["policies"][name]
            result.append({"thresholds":opts,"metrics":candidate["metrics"],
                           "negative_return_rate":candidate["negative_return_rate"],
                           "promotion_gate":report["promotion_gate"][name]})
    return {"scope":"development threshold sweep; local hash embeddings; no automatic selection",
            "results":result}
if __name__=="__main__":print(json.dumps(sweep(),ensure_ascii=False,indent=2))
