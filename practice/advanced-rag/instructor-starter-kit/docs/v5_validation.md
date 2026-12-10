# RAG v5 validation ledger

## Baseline
- 4860a1c includes Chapter 02 practice and local Markdown changes.
- User-reported offline regression: 419 passed; build passed.
- User-reported LCEL LIVE (2 questions): ABSTAIN, ANSWER; three valid citation IDs; no truncated answers. Server 13.507 / 14.911 s. Mean DB preflight+search 7.940 s.
- The full historical 124-item checklist is not available; no fabricated completion count.

## Batch 1
- Optional request-scoped personal PostgreSQL connection reuse, same authorization preflight before provider calls, no schema migration, no cross-request cache, no automatic retry.
- Explicit structured abstention without evidence, incomplete structured output fails closed, legacy teaching defaults unchanged.
- UI distinguishes incomplete, partial and withheld results; structured cited IDs distinguish actual citations from retrieved candidates.
- Theme-aware focus, Markdown and evidence styling. Added offline Python and Node tests.
- Reuse holds a connection/transaction while embedding is generated; assess actual latency and concurrency before promotion. Do not enable shared deployment changes without approval.

## Local verification after CI
Run existing offline regression, frontend build, and Node tests; use unique pytest basetemp on Windows.
For a controlled LIVE comparison set RAG_ANSWER_CHAIN=lcel, CHAT_MAX_TOKENS=2000, RAG_PROFILE=1 in the backend process, then compare RAG_PERSONAL_REUSE_CONNECTION=0 vs 1 with the same authorized two questions. No paid automatic retries. Check usage.timings_ms, source IDs, answer_status and actual evidence.
No guarantee of accuracy, real-world safety, or speed improvement until measured. Future retrieval, document, agent, and UI work is open.

## Batch 2
- Optional personal vector candidate rerank using existing BM25/RRF/coverage functions. Candidate-only, not full-corpus hybrid; filtering is separate, opt-in, and needs real validation. Vector remains default.
- Query elapsed-time UI, no fabricated processing-stage display.
- New ranking tests are synthetic and do not assert real-world retrieval quality.

## Batch 3
- Explicit structured citation IDs constrain the renderer; code and links preserve literal content rather than converting into nested anchors.
- Persistent Node tests run before the existing build command, including CI. No new dependency.

## Batch 4
- Opt-in authorized personal LIVE excerpt (bounded to 1600 characters, no arbitrary file read); API query responses are no-store. Citation click expands matching source text.
- Browser fixture tests now cover Markdown formatting, citation focus and source preview, PARTIAL/ABSTAIN, and truncated responses at existing light/dark viewport sizes. No provider calls.
- This is a retrieved text preview, not an original PDF viewer or geometric source highlight.

## Packaging compatibility
Node citation tests are at the Starter Kit root rather than tests/, because the existing .vercelignore excludes tests/. The build-time test therefore remains available to both CI and Vercel. The tracked .env.example exception is preserved.

## Batch 5: additional latency candidates
- One-query role/owner/RLS/privilege validation instead of three when explicitly enabled. Same checks, same failure behavior (configuration and statement timeout unchanged).
- Optional 128-entry, 300-second process-local embedding cache, partitioned by personal account/provider/model/credential digest. No plaintext query keys, disk cache, automatic retries or answer cache. Validate dimensions and nonfinite/zero vectors before insertion. Every request still performs database preflight.
- Candidate features default off. Compare independently against baseline and verify real PostgreSQL permissions before promotion. Cache hits skip only embedding; database and answer generation still execute.

## Batch 6 — PR review remediation
- Reject hidden/ambiguous Markdown citations, validate recognized numbers and units against adjacent cited text, and reject uncited numeric claims on LCEL. Conservative regex guard, not a full Markdown parser or semantic entailment verifier.
- Empty or truncated LIVE output now fails via existing 503 handler in both modes; no provider retry. MOCK contract preserved.
- Filter mode uses dense relevance when lexical terms are absent.
- Per-key in-process single-flight for overlapping embedding batches, bounded waiter timeout, failure releases ownership; no cross-process sharing.
- Reused DB connections limited to four concurrent requests per process; fail closed on overload. Still holds connection during embedding; keep disabled until authorized live load testing.
- New regression tests cover review cases. Full-corpus hybrid, semantic validation, real DB latency, actual data quality, complete UI design and Vercel deployment remain open.

## Batch 7 — compatibility checks
- Adjacent citations are allowed; model-provided HTML/links and unsupported explicit law/article references are rejected by conservative guards. These checks can over-reject and do not verify semantic relationships, legal applicability or real-world safety.
- Chapter 02 lab/extension unittest now runs in existing CI. Preview verification accepts a noninteractive approved URL, reports authentication errors separately, and does not change deployment protection.

## Batch 8 — independent personal lexical retrieval
- New opt-in full_hybrid/full_hybrid_filtered modes run parameterized BM25 across the authorized personal legacy table independently of dense candidates and fuse channels with fixed query-dependent RRF weights. No DDL or shared schema changes; vector remains default.
- SQL lexical matching uses lowercase substring term frequency and the existing 15s statement timeout. No Korean morphological analysis, FTS index, cross-encoder or proven optimal weights. SQL unit tests mock cursor; actual PostgreSQL execution plan, equivalence and latency still require personal-environment testing.

## Batch 9 — retrieval evaluation
- Offline development benchmark compares all five policies over labeled source/page pairs, including a multi-part case and negative query. Reports Hit@4, Recall@4, Precision@4, MRR@4, nDCG@4 and negative retrieval return rate. Run python -m scripts.eval_v5_retrieval.
- Uses local hash embeddings and in-memory BM25; results are not production DB or provider performance, held-out evaluation, or answer correctness. No automatic policy promotion.

## Batch 10 — final review scope
- Signed numbers, recognized measurement comparison and numeric range checks; line/row citation coverage and nonempty cited body. LCEL forbids code markup to avoid nested hidden citation ambiguity; the generic UI Markdown renderer still supports code. These conservative checks can reject valid prose and are not semantic entailment, full legal verification, or safety certification.
- Personal-only keyword normalization retains bounded exact code/article terms; case-insensitive regex matching shared by Python and parameterized SQL. Existing Agent keyword algorithm and default vector path unchanged. PostgreSQL regex/latency parity still needs live testing.
- Offline evaluator uses personal lexical matcher for full-hybrid candidates. No automatic promotion. Remaining feature work moves to a separate PR after this baseline is integrated.

- CI writes the labeled offline retrieval report as an artifact. A candidate is marked ineligible if hit/recall/MRR/nDCG drop or negative return rises compared to vector; development eligibility never authorizes LIVE promotion. Report fixtures are not independent held-out data. Default vector, DB reuse and caching defaults remain unchanged. Actual personal database performance and load testing remain local verification requirements.

## v6 retrieval / grounding candidate
- Opt-in adaptive evidence budget (2 exact / 4 general / 6 composite), exact-identifier filter and whole-chunk character budget, preserving default ranking and API.
- Optional administrator-local single-logit cross-encoder adapter, local-files-only, safetensors, bounded batches. No model weight or new dependency shipped; no real model run yet. Model score ranks candidates; not calibrated entailment.
- Optional strict extractive grounding and controlled ABSTAIN on rejected answer (separate verification_status). Default rule/error behavior remains. Not a semantic verifier and can reject valid paraphrases.
- Offline tests exercise the policies and a mock pair scorer. Actual model installation, checkpoint licensing, CPU/GPU latency and real-data accuracy remain local.

Additional candidate: RAG_GROUNDING_MODE=local_nli uses an administrator-reviewed local 3-way NLI checkpoint with explicit labels and safetensors, no automatic network or silent token truncation. Require entailment >= .90 and no cited source contradiction > .20 after existing deterministic checks. Scores are uncalibrated initial thresholds, not a proof of safety or truth. Mock-scorer regression only; real checkpoint and Korean evaluation require local installation and validation. Invalid exact tokens fail closed.
