# v10 LIVE 비교 게이트 (로컬 전용)

고정 역사 기준 2921 chat tokens / 13029.62 ms는 한 번의 실행이며 원래 질문 및 독립 정답 검증이 확인되지 않았다. 기존 합성 바이트 결과로 LIVE 절감률을 주장하지 않는다.

## 승인 전 준비
- 기존 .env와 개인 DB 보존. Git 상태 확인 후 PR head를 가져온다. 공유 Vercel/DB, 인증 설정은 변경하지 않는다.
- 동일 개인 자료 스냅샷, 동일 모델, 동일 질문 및 독립 정답/금지 사실/출처 페이지를 준비한다. 파일은 로컬 전용이며 Git에 추가하지 않는다.
- 비교 단계는 동일 B5 LCEL + vector + CHAT_MAX_TOKENS=2400 + RAG_PROFILE=1. 먼저 compact만 OFF/ON 비교한다. 적응형/문장 추출/추론 강도 변경은 후속 독립 실험. 답변·임베딩 캐시 OFF, 프로세스 재시작 및 동일 요청 순서. 공급자 프롬프트 캐시 사용량 별도 확인.
- 유료 호출은 별도 승인 범위 내에서만 실행한다. 기준선과 후보 각각 같은 case-file을 사용하고 repeat=1부터 시작한다. 최소 1개 정답 가능 + 1개 보류 사례(총 4 요청)가 필요하다. 기존 허용된 2 요청을 자동 확대하지 않는다.
- 기존 스크립트로 두 보고서를 만들고(실제 호출을 하지 않는 아래 비교 도구는 오프라인), 동일 조건임을 직접 확인한 경우에만 실행:
  `python -m scripts.eval_v10_live_compare baseline.json candidate.json --same-conditions`
- 동일 문항 ID/반복 횟수, rubric 항목 수(정답 가능: 필수 사실·출처 페이지 각 1개 이상; 보류: 금지 사실 1개 이상, 필수 사실·출처 0개), HTTP/LIVE/정답 상태/검증/출처, 답변 캐시 미사용, provider 사용량 및 양쪽 지연이 확인되어야 COMPARABLE. 비교 조건 확인 플래그는 사용자 확인이며 원문 동등성을 자동 증명하지 않는다.
- 실패 요청을 분모에서 제외하지 않는다. 정답 가능/보류를 분리하고 chat+planner 토큰 및 서버/클라이언트 지연의 평균·중앙값·최댓값을 기록한다. 추론 토큰 중복 합산 없음. 임베딩 토큰 제외. 미측정은 null, 역사 기준과 직접 비교 불가. 자동 승격 없음.
- 단일 반복의 결과는 신뢰구간이나 안정적인 P95를 의미하지 않는다. 실제 답변과 원문 대조가 최종 품질 판단에 필요하다.

## v15 identity gate
New LIVE reports include a keyed HMAC fingerprint of exact question and rubric, generated locally with the existing authorization token. Both reports must use the same case file and local token. Old reports without the fingerprint are HOLD, not directly comparable. No raw case content is exported. The fingerprint is not an authentication signature for the entire report; same-conditions attestation and independent labels are still required.

## v18 minimal local verification handoff (no execution here)
- Do not reuse the course's 30-call approval for this PR. Obtain explicit approval for the specific model, 4 RAG HTTP requests (up to 4 embedding and 4 final chat calls, planner disabled, no retries) and cost ceiling. Abort if the configured backend can make more calls. Actual billed cost requires verified unit prices.
- Make a local case file with at least one answerable question whose exact source/page and required facts you checked against the original PDF and one genuinely unsupported question. Do not infer the source/page from retrieval alone. Do not commit the file or .env. Validate without network using python -c "from scripts.v6_local_benchmark import load_cases; from pathlib import Path; print(len(load_cases(Path('C:/temp/rag-cases.json'))))".
- Use the existing local server and environment, keep model/retrieval/DB snapshot/grounding fixed. Compare compact-only OFF/ON first, other switches OFF, answer/embedding caches OFF, semantic planner OFF. Same server restart/conditions, no new DB writes. Do not run estimated 800 mode until the exact model tokenizer is independently verified. The 800 total-token target can still be evaluated from actual usage.
- Each phase: python -m scripts.v6_local_benchmark --live --repeat 1 --case-file C:/temp/rag-cases.json --report C:/temp/rag-baseline.json --stop-on-error (use a distinct new candidate filename for phase 2). Never start phase 2 after a failed baseline. Reports with an incomplete planned run are rejected. This is a minimum smoke A/B, not a statistically robust benchmark.
- Compare using python -m scripts.eval_v10_live_compare C:/temp/rag-baseline.json C:/temp/rag-candidate.json --same-conditions only if verified, and manually review actual answers/source pages locally. No automatic promotion or retries.
