# v11 800-token generation candidate
- RAG_LEAN_ANSWER=1 (default OFF) requires RAG_ANSWER_CHAIN=lcel and RAG_COMPACT_ANSWER=1.
- Final generation cap min(CHAT_MAX_TOKENS,800). No automatic paid retry, no relaxation of citation, numeric or sentence verification. 800 is not a total chat token ceiling and does not cover extra planner or embeddings.
- Short response keys d/s/t/r and decision A/P/N, metadata keys shortened; original text, material, notice, source, page and version retained. Full IDs restored using existing compact decoder. English instruction candidate is experimental; actual Korean response quality and tokenization require LIVE testing.
- Existing size-matched synthetic report now contains lean input/output byte counts and citation roundtrip. Not a provider token or latency measure.
- Keep baseline and v9 paths unchanged. Compare with 800 output cap in both arms; historical 2921-token run used cap 2400 and is not controlled A/B. Do not activate automatically. Avoid additional semantic planner calls during efficiency experiments.
