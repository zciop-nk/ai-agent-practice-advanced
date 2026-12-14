# v21 release gate — fixed scope, no more speculative feature cycles

Remote implementation and release acceptance are separate. The 25 PARTIAL entries were previously mixing both. Use the prior test evidence and the following completion criteria; do not declare deployment validated from CI.

- U02/U03/U04/U05: source-wide type/common spacing/radius/control tokens and all decorative UI SVGs; keyboard workflow and 12 browser environments. Remote gate: v21 CI PASS. Human visual review of new Preview still required.
- T04/D08: dedup provenance, exact parent offset and actual disposable pgvector migration/rollback tests (v20 13/13). Remote implementation verified. Personal parent migration remains disabled, separate approval.
- T05/T07/A01/A02/A04/A07/A08/U08/U09/U10: implemented and exercised by existing provider-intercepted, actual local graph/HTTP and browser regression. Actual service/model and authenticated personal acceptance remain separate.
- R04/R09/T09/P04/P05/Q03: actual answer/linked/latency/table/caption evidence is still incomplete; do not promote failed model candidates or extrapolate generated layout fixtures.
- Q02/Q04: targeted reviews and security regression exist; independent full review/audit not performed.
- Q06: local preflight and strict A/B instructions now provided. User acceptance and paid run remain outstanding.

Local preflight (no model API; optional read-only transaction, never migration):
`python -m scripts.v21_local_acceptance --pdf C:/temp/안전대_웹용.pdf --pdf C:/temp/안전대_인쇄용.pdf --env-file <existing .env> --read-personal-db --report C:/temp/rag-v21-preflight.json`

No credentials or document text in report. Original PDF and .env must not be changed. Parent tables absent is not an error; keep feature OFF. Exact registered chunk matching is not an independent semantic label. If parser quality blocks, do not ingest. For LIVE follow v10 handoff only with separate approval and independent original-page labels. Never automatically repeat prior course requests.

## v22 targeted remaining gates
v21 05e2f17 backend 707/707, frontend/parent-db PASS. Actual read-only inspection moved to a reusable connection-level function and tested in disposable pgvector; reject write-capable transaction and distinguish missing/mismatched text. Explicit dotenv interpolation disabled. Public KLUE corpus 48 disjoint labeled cases, 12 search policies with paired same-workload timing, separate oracle recovery and negative rate. Public PDF evaluation adds pinned independent upstream cell label and render artifact for visual review. No real model calls or personal DB writes. Full 167-file PR patch inventory scanned; targeted SQL and execution risks reviewed, not independent certification. Latest CI pending.

- R09: actual dated national law excerpts for a single same-document legal reference and naturally ambiguous reference. Added separate conservative review candidate with required version/document scope, no production activation. Six cases (one positive, five negative/ambiguity variations), compound article rejection. Not full legal QA or cross-document linking.

- Actual public corpus 24 answerable: Vector K4 span hit 54.17%; keyword K4 and hybrid K2/K4 75%; hybrid K2 mean context 1265.92 vs K4 1720.58 (same hit); oracle recovery returned 0/24 positive and 0/24 negative, no recovery promotion. Read-only pgvector verified expected 3 rows (1 exact, 1 mismatch, 1 missing), 128 registered and write-capable transaction rejected. Public layout first run failed missing Pillow; add pinned render-only dependency. Cross evaluation external HuggingFace 429; disable Xet for subsequent public runs, do not interpret network failure as model regression. Add static/dependency scanner workflow evidence with explicit findings/errors status; no independent certification.

## v23 targeted remediation
v22 1c380f0: 15/15 CI, backend 709, lecture 33, browser 12, axe 32/0. Security scanner reported Bandit 91 (3 high B324, 2 medium, 86 low), pip-audit 4 orjson advisories, npm audit 0. MD5 is only deterministic offline n-gram feature bucketing; SHA1 checks pinned Git blob IDs, not an authentication mechanism. Marked these explicitly non-security, preserving outputs. Do not suppress other findings. orjson 3.13.0 has no published upstream fixed version verified on 2026-12-14 (https://pypi.org/project/orjson/ and https://osv.dev/vulnerability/PYSEC-2026-4404). No speculative dependency substitution; release HOLD until resolved and retested. Scanner report now explicitly distinguishes release HOLD from execution success. Public native layout returned zero cells and no captions; added optional bounded pdfplumber local review path, all pages, original top-origin coordinates, no automatic ingestion. Compare same pinned public fixture against native results; upstream label is from pdfplumber itself, not independent accuracy evidence for that alternative. Actual LIVE/independent review remain outstanding. No paid calls/private DB/deployment.
