# v15 PR #14 re-review
Review starting head 5f866db, base 6bcd316, 135 changed filenames, diff 435903 characters. Full diff inventory; targeted inspection of runtime, budget, cache, retrieval, report, UI and tests. Not a claim every line received independent review.
P1 comparison integrity: previous comparator only checked same case IDs and rubric shape, so changed text with same counts could compare. New local HMAC fingerprint (same local auth secret) required for each LIVE case. Older reports without fingerprints HOLD; no raw question/rubric exported.
P1 missing usage: missing cache flag and truncation not assumed false for generation; require integer token counts and consistent planner usage. Budget holds/cached results cannot show target achieved. Cache rejects incomplete responses.
P1 context safety: partial overlap old IDs may pollute new explicit target; preserve comparative references. Protect English conditional/negative terms in budget window. New tests.
No shared DB, paid provider, deployment changes. Draft remains unmerged.

- Explicit cache/truncation flags now emitted for no-evidence and budget abstentions and cold generation even when caching disabled; otherwise strict comparator would hold every cold result. No-paid call flags preserved. NLI independent reject-only cascade and QA+NLI experimental Q/A hypothesis comparison added (no production promotion; hypothesis format uncalibrated).

- CI-only 1,000/10,000 synthetic 256-dimensional pgvector scale, exact scan vs HNSW recall/latency, verified plans and 4 concurrent workers. Existing 1536-dimensional test remains. No production index migration. Browser axe-core pinned CI-only WCAG 2/2.1 A/AA diagnostics on sampled desktop/mobile states; report violations instead of asserting an unverified zero count.
