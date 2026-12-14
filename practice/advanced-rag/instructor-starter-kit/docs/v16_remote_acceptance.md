# v16 fixed 60-item remote acceptance ledger

Starting head 715905c; all 11 jobs queued at first inspection. No provider requests, personal DB, deployment or shared settings. Status definitions: VERIFIED_SCOPED = observed passing evaluation/test on an identified earlier commit, not final acceptance; CI_PENDING = implementation/evaluation committed but not executed successfully on latest head; PARTIAL = earlier scoped implementation or evidence, not final acceptance; OPEN = remaining work. No item is marked complete just because code exists. Keep this list fixed until results and actual limitations are documented.

| ID | Item | Status |
|---|---|---|
| R01 | 한국어 QA 비교 | VERIFIED_SCOPED |
| R02 | QA+NLI | VERIFIED_SCOPED |
| R03 | NLI cascade | VERIFIED_SCOPED |
| R04 | 과도한 보류 | PARTIAL |
| R05 | Dense/BM25/Hybrid | VERIFIED_SCOPED |
| R06 | Top-K | VERIFIED_SCOPED |
| R07 | 선택적 rerank | VERIFIED_SCOPED |
| R08 | 복합 전체 근거 | VERIFIED_SCOPED |
| R09 | Multi-Hop | PARTIAL |
| R10 | 재작성 | VERIFIED_SCOPED |
| T01 | 800 다양성 | VERIFIED_SCOPED |
| T02 | 수치 보호 | VERIFIED_SCOPED |
| T03 | 최소 문맥 | VERIFIED_SCOPED |
| T04 | 중복 제거 | PARTIAL |
| T05 | 스키마 | PARTIAL |
| T06 | 정답 보존 | VERIFIED_SCOPED |
| T07 | 직접 원문 | PARTIAL |
| T08 | 병렬 | VERIFIED_SCOPED |
| T09 | 병목 | PARTIAL |
| T10 | 반복 | VERIFIED_SCOPED |
| A01 | 전체 경로 | PARTIAL |
| A02 | 부분 재실행 | PARTIAL |
| A03 | 재계획 품질 | VERIFIED_SCOPED |
| A04 | 오류 복구 | PARTIAL |
| A05 | 동시 실행 | VERIFIED_SCOPED |
| A06 | 주제 전환 | VERIFIED_SCOPED |
| A07 | 복수 대상 | PARTIAL |
| A08 | 저장 재개 취소 | PARTIAL |
| D01 | scale 결과 | VERIFIED_SCOPED |
| D02 | ef sweep | VERIFIED_SCOPED |
| D03 | 1536-d scale | VERIFIED_SCOPED |
| D04 | 동시 연결 | VERIFIED_SCOPED |
| D05 | cache 동시성 | VERIFIED_SCOPED |
| D06 | 갱신 삭제 | VERIFIED_SCOPED |
| D07 | embedding dedup | VERIFIED_SCOPED |
| D08 | 등록 parent | PARTIAL |
| P01 | 청킹 비교 | VERIFIED_SCOPED |
| P02 | size overlap | VERIFIED_SCOPED |
| P03 | 공개 다단 | VERIFIED_SCOPED |
| P04 | 표 | PARTIAL |
| P05 | 캡션 | PARTIAL |
| P06 | 스캔 실패 | VERIFIED_SCOPED |
| U01 | 여백 | VERIFIED_SCOPED |
| U02 | 타입 | PARTIAL |
| U03 | controls | PARTIAL |
| U04 | icons | PARTIAL |
| U05 | tokens | PARTIAL |
| U06 | states | VERIFIED_SCOPED |
| U07 | RAG UX | VERIFIED_SCOPED |
| U08 | Agent UX | PARTIAL |
| U09 | document UX | PARTIAL |
| U10 | CRUD UX | PARTIAL |
| U11 | quality IA | VERIFIED_SCOPED |
| U12 | WCAG | VERIFIED_SCOPED |
| Q01 | CI | VERIFIED_SCOPED |
| Q02 | review | PARTIAL |
| Q03 | 조합 | PARTIAL |
| Q04 | 보안 | PARTIAL |
| Q05 | 회귀 | VERIFIED_SCOPED |
| Q06 | 문서 | PARTIAL |

New evidence paths: v16-policy-grid.json (32 policies × 2 synthetic sets; 24 chunking combinations; 3 repeats per retrieval case), public-wire-tokens.json (8 added context variants), ci-vector-scale.json (ef_search 20/40/80/160 and 1/4/8 workers), browser quality navigation, cache mutation/deletion and overlapping embeddings tests. These are not production performance claims. Existing 124-item ledger remains historical; reconcile only after final CI results.

Prior 715905c parent-db PASS: 256-d 1k exact/HNSW 0.401/0.398 ms, recall 1.0; 10k 1.023/1.025 ms, recall .9167; no speed advantage, do not promote. Add 1536-d same fixed disposable table, exact-vs-HNSW and sweep. Add public pinned PDF smoke for Federal Register, figure/image structure, rotated annotation; generated fifth image-only page. Reranker evaluator now includes positive cases with no gold chunk and measures candidate skip without promotion. Agent targeted recovery preserves unresolved questions; avoid borrowing code from a separate task, nonfinite harness limit fails closed. Latest verification pending.

715905c offline regression 4/4 PASS, backend 655, lecture 33, browser all 12 width/theme cases and spacing assertions passed. Axe sampled 28 states, 12 violations (definition-list, scrollable-region-focusable). Inspected actual JSON and desktop screenshot overview. Fixed invalid hint outside dd and keyboard-focusable raw response; gate those two rules, keep full report for other violations. Latest fix pending CI. The 87ec1e4 256-d tuning run passed; 10k ef=20/40/80/160 recall .25/.425/.5917/.8083 respectively. This differs from prior run (.9167 ef80); no automatic ANN adoption. Final complete status not established.

87ec1e4 offline 4/4 PASS (661 backend, 33 lecture); 32/32 retrieval policies met both small synthetic fixture gates. Strict Vector K2 vs strict Hybrid K4: dev recall 1.0 both, context 118.75 -> 103.375 chars, mean median 1.511 -> 0.730 ms; challenge recall 1.0 both, context 42.0625 -> 34.75 chars, 0.917 -> 0.453 ms. No promotion; these fixtures do not distinguish all policies. Chunking 24 configurations, all exact offset coverage; boundary 128/0 preserved all three exact facts at 192.667 mean context chars. Earlier 4-worker wall measurement accidentally included subsequent 1/8-worker loops; invalid, fixed timer before those loops. New review: ledger replay now binds each vector to its recorded query, unplanned recovery queries use lexical-only hybrid without additional paid embedding; serialize event sequence, reject multi-sentence direct excerpt. New tests pending. All 60 tracked, not all accepted. No private changes.

## v17 follow-up
50b8e11 all 11 jobs PASS (backend 667, browser 12 environments, axe 28 states 0 violations). Korean QA exact 13/24, negative return 22/24; multilingual exact 14/24, negative return 13/24. QA+NLI exact 0/24 for both. Cascade support 82.5%, false support 2.5%, strong fraction 47.5% on 120-case holdout; selective rerank skipped zero. No promotion. Student 2026-12-14 local separate course run: 30 approved calls, 12082 chat tokens; not an A/B of this branch. PDF user measurements pypdf 4.6% vs pypdfium2 88.1% Hangul ratio, single run each, not extraction accuracy. Two user screenshots verified MOCK response only. New UI separates zero-call connectivity success from answer abstention and retains raw result. Concurrent vector cache writes serialized. New tests pending.

- v17 second disjoint NLI holdout (120, excludes prior 180), dual extractive exact-span agreement (48, excludes prior 72), fixed candidate thresholds, no auto promotion. Agent explicit 1..3 concurrency bound, default 2, paired actual LangGraph local delayed backend and targeted retry fixture with intercepted SDK, no provider calls. These evaluate scoped behavior, not real LLM answer quality. Latest CI pending.

## v18 closure review
Baseline aa14c5f: 13/13 CI, 672 backend + 33 lecture; 12 browser environments, 252 screenshots, 32 axe states/0 violations. Reviewed 153 changed-file inventory, no committed .env/key/database/PDF files in this list; this is not an independent security audit. Dual-span new 48: multilingual exact 37.5%, negative 45.83%; Korean exact 66.67%, negative 95.83%; dual same span exact 4.17%, false abstention 91.67%, negative 8.33%. Reject candidate. Second NLI cascade false support 10% (first 2.5%), no production promotion. All previous CI_PENDING evidence reconciled as scoped, not full acceptance. New v18 recovery checks all matching sentences, blocks ambiguous/conditional excerpts, forces extractive verification even in rules mode. Fact rubric prevents digit substring false matches. Axe now gates all reported WCAG violations. New regression pending. LIVE A/B, full human PDF ground truth, manual accessibility and full-file independent line review remain outstanding; do not mark complete. No personal DB/API/deployment edits.

v18 additional review: adaptive context cap must not drop a selected protected row, even for single-part questions; safe hold instead. Local benchmark optional stop-on-error records planned vs actual requests; strict comparator rejects incomplete plans. Minimal approved 4-request local A/B handoff documented. New tests pending. Actual performance, not estimated serialization, is final gate.

## v19 follow-up
6309438 all 13 CI jobs PASS, 687 backend + 33 lecture. Remaining review: rubric ignores citation ID and code content, distinguishes signed numbers; recovery checks uncompressed selected rows before admitting an excerpt, also requires its presence in prompt; linked merge preserves distinct source/page/version; quality report pagination and cancellation, diagnosis expansion. Scope remains 60. New tests pending. No personal DB/API/deployment changes.

- v19 evidence map: docs/v19_remaining_acceptance.md covers all 25 PARTIAL entries individually. Prior 6309438 real disposable parent lookup fresh 5.942ms/reused 0.874ms, 5 repeats, same result; generated PDF table cells 3/3, reading order exact, caption and ambiguity tests passed. 58e4e36 backend 696 PASS, frontend/parent DB PASS; newest commit adds material/notice-aware deduplication and full-source untrusted semantic-hop rejection. Keep experimental flags unchanged; actual release conditions remain outstanding.
