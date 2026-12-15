"""Strict offline comparison of two sanitized v6_local_benchmark LIVE reports.
No model calls, database access or automatic promotion. Historical reference is descriptive only.
"""
import argparse
import json
import math
import re
from pathlib import Path
from statistics import median, mean

HISTORICAL = {"chat_tokens": 2921, "server_ms": 13029.62,
              "scope": "single historical LIVE run; question and independent rubric unavailable"}

def numeric(x):
    return type(x) in (int, float) and 0<=x<1e12 and math.isfinite(x)

def tokens(row):
    # Missing provider usage is not zero, except an explicit zero-LLM, non-cache request.
    calls = row.get("llm_calls")
    if not numeric(calls) or int(calls) != calls:
        return None
    fields = [row.get("input_tokens"), row.get("output_tokens")]
    planner = [row.get("planner_input_tokens"), row.get("planner_output_tokens")]
    if calls == 0 and row.get("answer_cache_hit") is False:
        return 0 if all(x is None or x == 0 for x in fields + planner) else None
    if calls==0 or not all(numeric(x) and int(x)==x for x in fields):
        return None
    if planner == [None, None]:
        if calls != 1:
            return None
        planner = [0, 0]
    elif not all(numeric(x) and int(x)==x for x in planner) or (calls==1 and any(planner)):
        return None
    # Reasoning is already included in output. Embedding usage is excluded.
    return sum(fields + planner)

def valid(row):
    if (row.get("mode") != "LIVE" or row.get("http") != 200 or row.get("error")
        or row.get("budget_status") in ("ESTIMATE_EXCEEDS","USAGE_UNKNOWN")
        or row.get("rubric_labeled") is not True or row.get("expected_match") is not True
        or row.get("expected_status") != row.get("answer_status")
        or row.get("answer_present") is not True or row.get("truncated") is not False
        or row.get("citations_valid") is not True
        or (row.get("answer_rubric") or {}).get("rubric_pass") is not True):
        return False
    rubric = row["answer_rubric"]
    required, forbidden, pages = (rubric.get(k) for k in
        ("required_fact_count", "forbidden_fact_count", "expected_cited_pages"))
    if not all(type(x) is int and x >= 0 for x in (required, forbidden, pages)):
        return False
    # Reports may include counts from older clients; if present, they must agree.
    for total,hit,expected in (("required_fact_count","required_fact_hits",required),
                               ("forbidden_fact_count","forbidden_fact_hits",0),
                               ("expected_cited_pages","matched_cited_pages",pages)):
        if hit in rubric and (type(rubric[hit]) is not int or rubric[hit]!=expected):
            return False
    if row["answer_status"] in ("ANSWER", "PARTIAL"):
        return (required > 0 and pages > 0
                and row.get("verification_status") == "PASSED"
                and type(row.get("citation_count")) is int and row["citation_count"] > 0)
    return (row["answer_status"] == "ABSTAIN" and row.get("citation_count") == 0
            and required == pages == 0 and forbidden > 0)

def indexed(report):
    if report.get("live") is not True or not isinstance(report.get("results"), list):
        raise ValueError("two LIVE reports required")
    rows = {}
    for row in report["results"]:
        cid, repeat = row.get("case"), row.get("repeat")
        if not isinstance(cid, str) or not cid or type(repeat) is not int or repeat < 1:
            raise ValueError("invalid case identity")
        if (cid, repeat) in rows:
            raise ValueError("duplicate case/repeat")
        rows[cid, repeat] = row
    if report.get("complete") is False or ("planned_requests" in report and report["planned_requests"] != len(rows)):
        raise ValueError("incomplete planned run")
    if not rows or report.get("requests") != len(rows):
        raise ValueError("empty or incomplete report")
    return rows

def shape(row):
    rubric = row.get("answer_rubric") or {}
    return (row.get("expected_status"), *(rubric.get(k) for k in
            ("required_fact_count", "forbidden_fact_count", "expected_cited_pages")))

def stats(values):
    if not values or not all(numeric(x) for x in values):
        return None
    return {"mean": round(mean(values), 2), "median": round(median(values), 2),
            "max": round(max(values), 2)}

def reduction(old, new):
    return round(100 * (1 - new / old), 2) if numeric(old) and old > 0 and numeric(new) else None

def compare(base, candidate, *, same_conditions=False):
    a, b = indexed(base), indexed(candidate)
    if set(a) != set(b):
        raise ValueError("case/repeat mismatch")
    keys = sorted(a)
    groups = {"positive": [], "abstain": []}
    reasons = set()
    if not same_conditions:
        reasons.add("CONDITIONS_NOT_ATTESTED")
    for key in keys:
        x, y = a[key], b[key]
        fingerprints=[row.get("case_fingerprint") for row in (x,y)]
        if not all(isinstance(f,str) and re.fullmatch(r"[0-9a-f]{64}",f) for f in fingerprints):
            reasons.add("CASE_FINGERPRINT_MISSING")
        elif fingerprints[0]!=fingerprints[1]:
            reasons.add("CASE_FINGERPRINT_MISMATCH")
        if shape(x) != shape(y):
            reasons.add("RUBRIC_SHAPE_MISMATCH")
        groups["abstain" if x.get("expected_status") == "ABSTAIN" else "positive"].append(key)
        if not valid(x):
            reasons.add("BASELINE_QUALITY_FAILURE")
        if not valid(y):
            reasons.add("CANDIDATE_QUALITY_FAILURE")
        if x.get("answer_cache_hit") is not False or y.get("answer_cache_hit") is not False:
            reasons.add("CACHE_HIT_OR_UNKNOWN")
        if tokens(x) is None or tokens(y) is None:
            reasons.add("TOKEN_USAGE_MISSING")
        if not all(numeric(row.get(k)) for row in (x,y) for k in ("server_elapsed_ms","client_elapsed_ms")):
            reasons.add("TIMING_MISSING")
    if not groups["positive"]:
        reasons.add("NO_POSITIVE_CASES")
    if not groups["abstain"]:
        reasons.add("NO_ABSTENTION_CASES")
    def group_summary(keys):
        if not keys:
            return None
        result = {"requests": len(keys)}
        for side, rows in (("baseline", a), ("candidate", b)):
            result[side] = {"correct": sum(valid(rows[k]) for k in keys),
                            "chat_tokens": stats([tokens(rows[k]) for k in keys]),
                            "server_ms": stats([rows[k].get("server_elapsed_ms") for k in keys]),
                            "client_ms": stats([rows[k].get("client_elapsed_ms") for k in keys])}
        if not reasons:
            for metric in ("chat_tokens", "server_ms", "client_ms"):
                result[metric+"_median_reduction_pct"] = reduction(
                    result["baseline"][metric]["median"], result["candidate"][metric]["median"])
        return result
    positive = group_summary(groups["positive"])
    abstain = group_summary(groups["abstain"])
    # 800 total chat tokens is a separate quality-conditioned target, not max_tokens.
    # Count every request; failed or unmeasured requests cannot pass the target.
    under_budget = sum(valid(b[k]) and tokens(b[k]) is not None and tokens(b[k]) <= 800
                       for k in keys)
    total_budget = {"limit_chat_tokens":800,"requests":len(keys),
                    "quality_and_budget_pass":under_budget,
                    "status":"HOLD" if reasons else ("PASS" if under_budget==len(keys) else "FAIL"),
                    "embedding_tokens_excluded":True}

    # Historical single-run figures are not eligible for causal claims.
    return {"historical_reference": HISTORICAL, "comparison_status": "HOLD" if reasons else "COMPARABLE",
            "hold_reasons": sorted(reasons), "positive": positive, "abstain": abstain,
            "total_token_target":total_budget,
            "historical_comparison_status": "NOT_COMPARABLE", "promotion_allowed": False,
            "scope": "independent rubric proxy; no semantic accuracy guarantee; chat+reported planner tokens; no embedding tokens"}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--same-conditions", action="store_true",
                        help="attest same model, original case file, DB snapshot, cap and measurement conditions; caches off")
    args=parser.parse_args()
    try:
        result=compare(json.loads(args.baseline.read_text(encoding="utf-8")),
                       json.loads(args.candidate.read_text(encoding="utf-8")),
                       same_conditions=args.same_conditions)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print("INVALID_COMPARISON_REPORT")
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result["comparison_status"] != "COMPARABLE")

if __name__ == "__main__":
    raise SystemExit(main())
