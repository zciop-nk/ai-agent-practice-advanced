# v13 additional remote candidates
- Estimated total chat budget: explicit model/tokenizer, provider framing reserve 96, minimum output reserve 96, no semantic planner. Default OFF. Do not confuse predicted capacity with provider billing; actual measurements and failed-budget cases tracked.
- Local NLI alternative mDeBERTa-v3-base-mnli-xnli, MIT, fixed revision 704310ca0bb8eb15bca150fc1e11083cd423dd02. Same fixed KLUE sample, no remote inference or paid call. No automatic activation.
- Cross-Encoder length-sorted batches restore original score order. Optional skip when all candidates fit final K, with no recall-set improvement claim; default OFF. Actual latency and ordering effects require comparison.
- PDF caption candidates require one-to-one assignment; ambiguous duplicate caption not promoted.
- Private DB/API/production deployment not touched.

Additional remote changes: disposable pgvector 1536-d search with 128 fixture rows, same-result cold/reused and hybrid timings. Review-only candidate threshold split and synthetic UI. Explicit original-text lookup bypasses chat only for a unique, complete, verified single-sentence exact-identifier chunk; opt-in, extractive mode only, PARTIAL with visible raw-quote scope. No generic zero-LLM factual answer claim.

Browser regression 8fe9843 exposed a missing visible focus indicator on custom file input. Keep the test; use the actual file input focus state to display the adjacent label outline. Latest CI required.
