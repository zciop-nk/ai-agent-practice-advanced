# v14 remote regression expansion
- Prior final v13 all eight CI jobs passed.
- Multi-hop: explicit single anchor, same-sentence reference, unrelated prefix ambiguity rejected. Still bounded one extra query.
- Composite: do not inherit old subject when later clause contains explicit code or grammatical subject.
- Targeted Agent recovery: do not repeat identical empty searches; transient failures remain bounded by existing harness.
- Independent NLI: prior 60 excluded, 120 new balanced KLUE examples, fixed MiniLM/mDeBERTa/mean/agreement policies; no automatic promotion.
- Browser: review-only candidate actual expandable UI fixture and no overflow; distinct from answer.
- Private data, paid calls and shared settings untouched. Public tests are not production quality proof.

- Annotated generated PDF: native parser against known merged-cell coordinates, two-column order, unique and ambiguous image captions. Report failures rather than silently omit; not a human-annotated external benchmark.
- Controlled paired Cross-Encoder batch comparison: same model, same pairs, alternate order, report score deltas and Top-4 equivalence.

- Local NLI agreement adapter is opt-in and requires two distinct local checkpoint paths; min entailment/max contradiction with no download or auto promotion.
- Public extractive QA candidate: MIT SQuAD2-trained mDeBERTa, fixed commit 08d6e89, KLUE 24 calibration + 48 disjoint heldout cases. Exact offset spans, null margin, no generated answer and no production integration.

- Optional lean common metadata packing: exact reconstruction before choosing smaller UTF-8 serialization; preserves full evidence text and source fields. Default OFF. Actual o200k_base public tokenizer string counts on same-size synthetic fixture, excluding framing/reasoning; no paid provider calls.

- Browser artifacts 240 generated. Desktop/mobile visual sampling exposed long evidence lists. Keep first six visible; remaining sources use native accessible disclosure, retain IDs and DOM, auto-open all ancestor details on citation navigation. Keyboard and hidden-target regression added; latest CI required.

- Tokenizer result 2041 legacy / 1353 compact / 1272 lean / 1265 packed serialized tokens (same synthetic question, no framing/reasoning). Full context does not fit 800. Add separate conservative opt-in sentence-window policy with exact contiguous source text, all rows and all explicit lexical parts preserved, no trimming numeric/conditional/linked/contextual cases. Separate explicit-part fixture measures actual tokenizer sizes; not factual LIVE quality proof.
