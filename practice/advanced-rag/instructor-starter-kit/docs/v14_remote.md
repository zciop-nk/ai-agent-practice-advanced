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
