# 산업안전 RAG — Chapter 01 실습 포트폴리오

검증일: 2026-12-10 (KST). 검증 기준 커밋: `27bab48718a4e9d4bd49e705aa3dfc693a3cbea9`.
[개발 Draft PR #8](https://github.com/zciop-nk/ai-agent-practice-advanced/pull/8)

## 문제와 개선

- 한글 PDF에서 기존 pypdf 추출 품질 게이트가 실패하여 PDFium 기반 fallback으로 전환한다. 페이지별 품질 검사와 청크 수 확인 후에만 적재한다.
- 공용 Supabase REST 연결 대신 개인 PostgreSQL 스키마의 테이블 및 벡터 검색 함수를 사용하는 경로를 추가했다. 개인 계정, 테이블 소유자, RLS, 접근 권한을 확인하고 스키마 식별자와 쿼리 값은 안전하게 처리한다.
- 복합 질문은 최대 두 부분으로 분리하고 원질문과 함께 벡터화하여 검색한다. 후보를 선택해 중복을 제거한다.
- React에서 MOCK 연결 확인, 합성 문서 OFFLINE 검색, 승인된 LIVE 질의를 분리한다. OFFLINE 검색은 후보 및 원문 발췌, 출처, 실행 과정과 원문 대조 상태를 제공한다. 의미 검증을 수행하지 않은 결과는 그렇게 표시한다.

## 실제 검증 증거

| 구분 | 관측 결과 | 상태 |
|---|---|---|
| PDF 추출 및 청킹 | 3페이지, 3청크, 페이지별 371/476/674자 | PASS |
| 개인 DB | RLS 활성화, 개인 소유자, 벡터 1536차원, 테스트 삽입/검색/롤백 성공 | PASS |
| 실제 적재 | 3청크, 임베딩 요청 1회, DB 쓰기 1회 | PASS |
| LIVE 단일 질의 | 핵심 근거 p.3, 검색 1회, 임베딩/LLM 각 1회 | PASS (관측 1문항) |
| LIVE 복합 질의 | 핵심 근거 p.1–2, 질문 부분 2개, 검색 3회, 임베딩/LLM 각 1회 | PASS (관측 1문항) |
| LangSmith | 인증 및 별도 합성 Trace 저장/최신 SDK 조회 성공 | 실제 RAG 자동 Trace 미확인 |
| React | MOCK 화면 및 OFFLINE Hybrid 질문 1건, 원문 발췌와 페이지/버전/단계 표시 | 후보 상세 펼침 검수 남음 |
| 로컬 회귀 | 408 passed, 5 warnings; 추적 설정 정리 후 관련 테스트 6 passed, 경고 미출력 | PASS (기존 백엔드 기준 회귀 및 별도 개인 DB 실측) |
| 로컬 빌드 | Vite build 성공, 863ms | PASS |
| 원격 CI | [48441521500](https://github.com/zciop-nk/ai-agent-practice-advanced/actions/runs/48441521500) backend/frontend/browser 성공 | PASS (위 기준 SHA) |
| Vercel Preview | 기준 SHA 배포 상태 success | 해당 Preview의 health/MOCK 직접 확인 남음 |

실제 모델 호출 누계: 임베딩 3회, LLM 2회(위 적재 및 두 질의). 실제 비용 및 전반적 정확도는 미측정. 검색 후보 9개는 3개 고유 청크의 중복을 포함하며, 후보와 실제 인용은 구분해야 한다. 질문 2건 성공은 전체 평가셋의 성능을 뜻하지 않는다.

## 남은 검증 및 안전 경계

- 실제 RAG 자동 Trace, 최신 Preview health/MOCK, 검색 후보 펼침 UI 확인.
- 출처 표기 통일 및 실제 인용과 검색 후보 분리, 별도 평가셋과 개인 DB 전용 회귀 강화.
- 개인 DB 경로는 현재 일반 RAG 적재/검색 범위이며 LIVE Agent 및 온라인 문서 적재 이관은 미완료.
- 승인 없는 LIVE 실행 및 공용 DB 변경 금지. 공개 포트폴리오에 비밀값, 보호된 Trace 링크, 실제 문서 본문을 포함하지 않는다. main 병합과 운영 배포는 별도 승인 사항이다.

## Chapter 02 기초 실습 연결

STEP 01–04 로컬 검증: Python 3.12.10, langchain-core 1.9.0, pydantic 2.14.4, langchain-openai 1.8.6, pip check 정상. System/Human 메시지, 프롬프트 변수 치환 및 의도된 누락 변수 KeyError, Fixture 응답 8개/10개/보류 확인. 합성 데이터이며 모델 API 호출 없음. STEP 05 이후 및 B0/B1은 별도 진행.


## 후속 실습 확인 (2026-12-10)

- Chapter 01 기존 실제 RAG 자동 Trace의 상태를 재조회하여 `success` 확인. 첫 조회의 상태 불일치는 최종 성공으로 회복되었으며 재조회 과정에서 추가 모델 호출 없음. 브라우저 LIVE UI는 별도 확인 대상.
- Chapter 02 STEP 01–09, 11–12, B0/B1 로컬 실습 PASS. 기존 12개 unittest PASS. B2 모델은 근거와 수량이 일치하는 완전한 문장을 반환했으나 기존 Exact Match는 FAIL; 좁은 합성 수량 평가를 보완했다.
- Chapter 02 B5: 기존 API 계약 보호를 위해 `RAG_ANSWER_CHAIN=lcel` 설정에서만 새 LCEL 구조화 응답 경로를 사용. 기존 MOCK·legacy 기본값 유지. 새로운 검증 코드의 실행/CI, B3 반복 측정, B4 Trace, B5/B6 최종 회귀와 Preview 증거는 실행 후 기록한다.
