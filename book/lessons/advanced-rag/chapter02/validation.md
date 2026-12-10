# Chapter 02 학생용 검증 기록

환경 / Python 경로 / 패키지 버전 / 코드 SHA / 실행 일시: 학생 기록

| STEP | 실제 출력·오류·복구 | 판정 |
|---|---|---|
| 01 | | NOT_RUN |
| 02 | | NOT_RUN |
| 03 | | NOT_RUN |
| 04 | | NOT_RUN |
| 05 | | NOT_RUN |
| 06 | | NOT_RUN |
| 07 | | NOT_RUN |
| 08 | | NOT_RUN |
| 09 | | NOT_RUN |
| 10 | | NOT_RUN |
| 11 | Batch/Async: 8개, 10개, 근거 부족으로 보류 | PASS |
| 12 | Stream: 8, 개 (Fixture) | PASS |
| 13 | 44개 unittest OK (원격 브랜치 통합 후 0.141초) | PASS |
| 14 | 로컬 Health ok / instructor-poc, 법령 regulation·예방 prevention, MOCK 보류 및 빈 sources, embedding/LLM 0회. 최신 DB·Preview 확인은 별도 필요 | PARTIAL |
| LIVE / Preview | B2 합성 LIVE PASS (리팩터링 전); B5 실제 RAG LIVE 및 Preview 접속 검증 미실행 | HOLD |

STEP 03: 질문 변경 및 누락 변수 오류 기록. STEP 05: 실제 타입, isinstance 결과, 문자열 값 기록. STEP 09: A/B/C 각각의 스키마 및 내용 판정 기록. STEP 13: 테스트 수 및 결과. STEP 14: 기존 API/UI 회귀 결과.

모델 API 호출 수 / DB 쓰기 / 실제 측정 시간: 학생 기록. 측정하지 않은 값은 NOT_RUN. 합성 결과를 실제 모델 정확도로 해석하지 않는다. 비밀키·실제 문서 원문은 제출하지 않는다.

[Chapter 01 학생 평가 양식](../chapter01/baseline_evaluation.md)

## 2026-12-10 추가 검증 기록

- 검증 기준: PR #15의 `7d8d355` 및 해당 변경 전후 로컬 사용자 제공 실행 로그. 최신 main 통합 이후 결과는 별도 갱신한다.
- Python: 3.12.10 (B2 Trace runtime); 최종 환경의 패키지 버전 및 STEP 01~10의 개별 증빙은 미수집. NOT_RUN은 이 문서에서 개별 실행 증빙을 확정하지 못했다는 의미.
- B1: Fixture 정답 8개 / FALL-01 / abstained=false; UNKNOWN_SOURCE_REJECTED; 빈 근거 보류. 외부 모델 호출·DB 쓰기 0회.
- B2: 실제 합성 답변의 원본 Exact Match=False, 정규화 수량/출처/보류=True, LIVE PASS (리팩터링 전, 209 tokens: 입력 174, 출력 35). 리팩터링 후 동일 응답의 로컬 Replay PASS 및 preflight PASS. 최신 버전 외부 LIVE는 미재실행.
- B3: 합성 지연 0ms 및 50ms, warmup=2/repeat=5, 모든 실행 결과 일치. 50ms 중앙값: invoke 154.91ms, batch(c=2) 106.66ms, async 62.48ms, stream 단일 질문 첫 조각 51.84ms / 전체 64.73ms. 0ms 중앙값: 1.24/3.33/3.94ms, stream 0.55/0.76ms. 실제 모델 지연이나 서비스 부하 시험은 아님.
- B4: 독립 Trace Fixture PASS, 모델 API/DB 쓰기 0회. 기존 Run ID의 LangSmith 웹 수신 확인 필요 (Trace 원문 및 비밀정보 미기재). 최종 리팩터링 후 trace preflight PASS.
- STEP 14: Starter Kit 419개 통과(사용자 확인, 이전 로컬 기준), 집중 테스트 9개 PASS, React 빌드 3.33초. 최초 174개 setup 오류는 Windows pytest 임시 폴더 접근 권한 문제로 별도 경로 사용해 복구. 로컬 API MOCK 검증 PASS. 최신 개인 DB 읽기 전용 점검과 인증 Preview UI/health/MOCK은 확인 필요.
- B5: 기존 api/rag_lcel.py 및 api/index.py에 opt-in LCEL 답변 생성, 출처 검증, 호출 한도/타임아웃/재시도 제한/usage 보존 구현 확인. 단, 기존 StateGraph를 유지하는 구조로 교안의 일반 Python 순차 호출 목표와 차이가 있음. 합성 집중 테스트와 MOCK만 확인; 승인된 실제 LIVE 및 교안 선행 조건 확인 전 HOLD.
- B6: PR #15 생성. 기존 커밋 `7d8d355`의 Actions #77 backend/frontend/browser 작업 모두 success, Vercel commit status success. 최신 main 통합 커밋의 CI와 Preview 실제 접근 검증은 별도 기록 필요.
- [ ] B4 웹 수신 확인
- [ ] 최신 개인 DB·Preview 기준 확인
- [ ] B5 실제 LIVE LCEL (전송 및 비용 승인 후 최소 1~2건, 또는 HOLD)
- [ ] main 통합 후 CI 및 Preview 재검증
- [ ] 최종 제출 상태 기록

합성 평가의 PASS를 범용 RAG 정확도나 실제 DB/모델 서비스 성공으로 해석하지 않는다. API 키, 토큰, DB 연결 문자열, 실제 원문, Trace 원문은 커밋하지 않는다.

## 2026-12-10 main 병합 후 기준선 및 B5 후속

- #15 병합 SHA `a6c9559`, Python 3.12.10, pip check 정상.
- 사용자 로컬 로그: pytest 528 passed (36.23초), 개인 DB 권한/스키마 확인 PASS, 청크 3개. 프론트엔드 9/9 PASS, Vite 빌드 2.01초.
- B4 웹 수신 및 기존 Preview 확인: 사용자 완료 보고, 세부 Run ID/Preview SHA·응답 캡처는 추가 확인 필요.
- B5 후속: 일반 `/api/query`의 LCEL 선택 시 route → retrieve → specialist(LCEL chain.invoke) 순차 실행. 기존 legacy 및 별도 SSE/Agent 경로는 유지. 기존 응답 필드와 인증/요청 한도/타임아웃/재시도/출처 검증 로직 재사용.
- 합성 B5 안전성 테스트 추가: 정상, 후보 외 인용 거부, 빈 근거, 계정/스키마 불일치, 인증/한도, 모델 실패, MOCK 두 분기. 실행 결과 및 LIVE는 아직 미확인.

### B5 실제 LIVE 1차 및 후속 개선
- `298f1cd`: 로컬 신규 B5 테스트 8/8 PASS (2.96초), Actions #80 backend/frontend/browser PASS, Vercel 상태 success.
- 승인된 LIVE 1차: HTTP 503, 서버 로그 `ValueError where=answer_guard.py:143`. 문장별 인용 커버리지 검증의 `uncited sentence before citation` 조건에 걸림. 실제 모델 답변 원문 및 토큰 수는 미확인. 검증 실패 답변 미노출 확인. LIVE 답변 품질 판정 FAIL/HOLD, 추가 호출 자동 수행하지 않음.
- 후속: 문장별 인용의 금지/허용 예시 및 동일 출처 반복 규칙을 LCEL 프롬프트에 명시. 기존 검증기와 기본 오류 정책은 유지. 인용 누락 거부, 문장별 인용 성공, 선택적 안전 보류와 usage 보존, 프롬프트 규칙 테스트 추가. 실제 모델 개선 여부는 승인된 추가 LIVE 검증 전 미확인.

### B5 실제 LIVE 재검증 및 B6 CI (2026-12-10)
- `80c645a` 로컬 B5 집중 테스트: 12/12 PASS (3.66초). Actions #81 backend/frontend/browser 전체 success, Vercel 배포 상태 success.
- 동일 질문 2차 LIVE: HTTP 503, `LengthFinishReasonError` (`_completions.py:110`), 출력 한도 800. 미완성 응답 노출하지 않음. 토큰 실측 미확인.
- 동일 질문 3차 LIVE: `CHAT_MAX_TOKENS=2400` (로컬 프로세스 한정, 영구 설정 변경 없음), `answer_status=ANSWER`, `finish_reason=stop`, truncated=false, empty_answer=false. 개인 postgres / poc_match_chunks, 후보 3개, 선택 3개, 인용 ID 3개, 검색 쿼리 1회, LLM HTTP 요청 1회, context_chars=1521, vector 검색. 사용자 제공 결과에서 모델 입력 1970, 출력 951(추론 222 포함), 합계 2921 토큰(embedding 별도), 전체 13029.62ms.
- 기술 실행 및 기존 출처/수량/커버리지 게이트: PASS. 응답 전문 및 원문 독립 대조는 미확인; 실제 사실 정확도 확정하지 않음. 단일 실행 성공은 반복 성공률이나 범용 정확도를 보장하지 않음. 전체 회귀 로컬 540개 목표의 실제 실행 결과, 최신 인증 Preview 접속 증빙은 추가 확인 필요.
- 추가 LIVE 재실행 불필요: 기존 성공 응답과 원문을 로컬에서 대조. 비용/개인정보 보호를 위해 원문, 전체 인용 ID, 키, 인증정보는 문서에 포함하지 않음.
