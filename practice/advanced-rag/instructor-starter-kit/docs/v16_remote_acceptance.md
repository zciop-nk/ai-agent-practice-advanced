# v16 fixed 60-item remote acceptance ledger

Starting head 715905c; all 11 jobs queued at first inspection. No provider requests, personal DB, deployment or shared settings. Status definitions: CI_PENDING = implementation/evaluation committed but not executed successfully on latest head; PARTIAL = earlier scoped implementation or evidence, not final acceptance; OPEN = remaining work. No item is marked complete just because code exists. Keep this list fixed until results and actual limitations are documented.

| ID | Item | Status |
|---|---|---|
| R01 | 한국어 QA 비교 | CI_PENDING |
| R02 | QA+NLI | CI_PENDING |
| R03 | NLI cascade | CI_PENDING |
| R04 | 과도한 보류 | OPEN |
| R05 | Dense/BM25/Hybrid | CI_PENDING |
| R06 | Top-K | CI_PENDING |
| R07 | 선택적 rerank | CI_PENDING |
| R08 | 복합 전체 근거 | CI_PENDING |
| R09 | Multi-Hop | PARTIAL |
| R10 | 재작성 | CI_PENDING |
| T01 | 800 다양성 | CI_PENDING |
| T02 | 수치 보호 | CI_PENDING |
| T03 | 최소 문맥 | CI_PENDING |
| T04 | 중복 제거 | PARTIAL |
| T05 | 스키마 | PARTIAL |
| T06 | 정답 보존 | CI_PENDING |
| T07 | 직접 원문 | PARTIAL |
| T08 | 병렬 | OPEN |
| T09 | 병목 | PARTIAL |
| T10 | 반복 | CI_PENDING |
| A01 | 전체 경로 | PARTIAL |
| A02 | 부분 재실행 | PARTIAL |
| A03 | 재계획 품질 | OPEN |
| A04 | 오류 복구 | PARTIAL |
| A05 | 동시 실행 | OPEN |
| A06 | 주제 전환 | CI_PENDING |
| A07 | 복수 대상 | PARTIAL |
| A08 | 저장 재개 취소 | PARTIAL |
| D01 | scale 결과 | PARTIAL |
| D02 | ef sweep | CI_PENDING |
| D03 | 1536-d scale | CI_PENDING |
| D04 | 동시 연결 | CI_PENDING |
| D05 | cache 동시성 | CI_PENDING |
| D06 | 갱신 삭제 | CI_PENDING |
| D07 | embedding dedup | CI_PENDING |
| D08 | 등록 parent | PARTIAL |
| P01 | 청킹 비교 | CI_PENDING |
| P02 | size overlap | CI_PENDING |
| P03 | 공개 다단 | CI_PENDING |
| P04 | 표 | PARTIAL |
| P05 | 캡션 | PARTIAL |
| P06 | 스캔 실패 | CI_PENDING |
| U01 | 여백 | CI_PENDING |
| U02 | 타입 | PARTIAL |
| U03 | controls | PARTIAL |
| U04 | icons | PARTIAL |
| U05 | tokens | PARTIAL |
| U06 | states | PARTIAL |
| U07 | RAG UX | PARTIAL |
| U08 | Agent UX | PARTIAL |
| U09 | document UX | PARTIAL |
| U10 | CRUD UX | PARTIAL |
| U11 | quality IA | CI_PENDING |
| U12 | WCAG | CI_PENDING |
| Q01 | CI | CI_PENDING |
| Q02 | review | PARTIAL |
| Q03 | 조합 | PARTIAL |
| Q04 | 보안 | PARTIAL |
| Q05 | 회귀 | CI_PENDING |
| Q06 | 문서 | PARTIAL |

New evidence paths: v16-policy-grid.json (32 policies × 2 synthetic sets; 24 chunking combinations; 3 repeats per retrieval case), public-wire-tokens.json (8 added context variants), ci-vector-scale.json (ef_search 20/40/80/160 and 1/4/8 workers), browser quality navigation, cache mutation/deletion and overlapping embeddings tests. These are not production performance claims. Existing 124-item ledger remains historical; reconcile only after final CI results.

Prior 715905c parent-db PASS: 256-d 1k exact/HNSW 0.401/0.398 ms, recall 1.0; 10k 1.023/1.025 ms, recall .9167; no speed advantage, do not promote. Add 1536-d same fixed disposable table, exact-vs-HNSW and sweep. Add public pinned PDF smoke for Federal Register, figure/image structure, rotated annotation; generated fifth image-only page. Reranker evaluator now includes positive cases with no gold chunk and measures candidate skip without promotion. Agent targeted recovery preserves unresolved questions; avoid borrowing code from a separate task, nonfinite harness limit fails closed. Latest verification pending.

715905c offline regression 4/4 PASS, backend 655, lecture 33, browser all 12 width/theme cases and spacing assertions passed. Axe sampled 28 states, 12 violations (definition-list, scrollable-region-focusable). Inspected actual JSON and desktop screenshot overview. Fixed invalid hint outside dd and keyboard-focusable raw response; gate those two rules, keep full report for other violations. Latest fix pending CI. The 87ec1e4 256-d tuning run passed; 10k ef=20/40/80/160 recall .25/.425/.5917/.8083 respectively. This differs from prior run (.9167 ef80); no automatic ANN adoption. Final complete status not established.
