# PR #14 병합 후 리뷰 및 개선 계획
기준: main 4becfbd, PR14 head d8cec1b, 21/21 CI, backend 786/786. 기존 실험은 서비스 기본값으로 승격하지 않음.

## 실제 확인한 리뷰 사항 및 이번 수정
- P1 agentic/retrieval.py SupabaseSearchBackend.search: BM25 corpus는 material scope를 검사하지만 hybrid RPC vector/keyword 행은 미검사. 모든 채널을 scope 제한 시 검증.
- P1 api/index.py answer_execution: 원본 ID dict가 중복 ID의 원본을 덮어쓸 수 있음. LCEL 준비 전 중복 거부.
- P1 scripts/extractive_recovery.py recover: 일반 생성 후 fallback에서 synthetic/notice 원문을 범위 설명 없이 인용할 수 있음. 해당 매치 차단, 원본 metadata 비교. 
- P2 scripts/verified_answer_cache.py cached_result: prior planner HTTP llm 호출을 0으로 덮어씀. 기존 횟수 보존.
- P2 api/index.py async_specialist: 동기 토크나이저/근거 발췌/예산 준비가 event loop를 차단. 로컬 준비만 worker로 이동, 실제 provider 요청은 기존 async 경로 유지.

## 성능 방향 전환
세 모델 union 후보 42/48=87.5%, fresh 10/12=83.33%; 기존 최고 26/48=54.17%, 신규 fusion 25/48=52.08%, learned 17/48=35.42%. 대형 독해 모델 자체 22/48=45.83%; 반복적인 rank fusion/작은 생성형 모델/선별기 조정은 승격하지 않는다.
이번에는 KLUE 공개 train split에서 validation 전체의 정규화 문서 및 GUID를 제외하고 별도 256 positive + 128 impossible을 결정적으로 추출, BERT QA 마지막 두 encoder layer와 head만 2 epoch 학습한다. 학습에만 정답 offset 사용, 원래 문자 범위를 검증한다. 기존 paired 48/24 및 fresh 12/6 동일 검색 결과에서 base vs adapted, fixed threshold 0/10, primary gate, 후보 ceiling 및 stage latency를 평가한다. weights는 임시 디렉터리에서만 저장; 결과 JSON만 산출. 라이선스 CC-BY-SA-4.0 준수, 자동 배포/승격 금지. 테스트 미실행 상태로 새 CI 검증 필요.

## 남은 P0/P1
- 실제 개인 PDF/DB, LIVE A/B 정확도·800 토큰·응답시간·토큰 사용량: 로컬/별도 승인 없이는 검증 불가.
- 오답률과 false abstention을 동시에 개선; 90%/5% 목표 충족은 아직 입증되지 않음.
- 문서 압축 후 근거 유지율, PDF 표/이미지/캡션 독립 gold 검수, 보안 및 UI 독립 사용자 검수.
- 실패한 비교 모델의 CI 비용 절감은 평가 재현성 및 체크 정책 유지하며 별도 검토.
범위: 이번 리뷰는 변경 파일 목록과 핵심 runtime/evaluation 경로 집중 검토이며 221개 전체 독립 라인 감사는 아님. 기존 main 병합 후 별도 draft PR에 개발하며 공유 DB/서비스 설정/유료 API 변경 없음.
