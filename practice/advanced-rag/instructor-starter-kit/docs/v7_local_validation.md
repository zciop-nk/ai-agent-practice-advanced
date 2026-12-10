# v7 로컬 실측 순서 (최신 PR 통과 후 실행)

개인 스키마 및 토큰 값은 공유하지 않는다. 공용 스키마 변경·무단 재등록·Vercel 배포는 하지 않는다. 기존 .env와 .env.local은 유지한다. 로컬 변경이 있으면 자동 pull/reset/clean하지 않는다.

1. PowerShell B에서 저장소 git status 확인, #14의 최종 검증 SHA를 확인하여 fetch/checkout. .env는 출력하지 않는다.
2. 기존 가상환경과 node_modules를 사용하여 회귀 테스트 및 빌드. Windows pytest는 고유 --basetemp 사용. 외부 연결 없이 LIVE_ENABLED=0, LANGSMITH_TRACING=false, LANGCHAIN_TRACING_V2=false, PYTHON_DOTENV_DISABLED=1.
3. 로컬 API와 Vite를 별도 터미널에서 시작. MOCK 기본 평가: python -m scripts.v6_local_benchmark. 합성 검색 정책 비교: python -m scripts.eval_v7_combinations.
4. 승인된 개인 DB 읽기 전용 확인. 프로파일링을 켠 LCEL baseline에서 실제 2개 요청만 실행: python -m scripts.v6_local_benchmark --live. 사용자 동의 없이 유료 호출을 늘리지 않는다. 비교 정책은 동일 질문, 동일 모델, 동일 자료에서 별도 서버 재시작으로 검증한다.
5. 실제 PDF가 있는 경우: python -m rag_quality_v4.local_query --pdf <경로> --question <질문> --chunking bounded_parent --layout-regions --highlight-output <새 PDF 경로>. 출력에는 실제 문서 내용이 포함될 수 있으므로 로컬에만 보관하고 공유 전 검토한다. 좌표 후보가 없으면 강조하지 않는다.
6. Cross-Encoder/NLI 모델은 검토된 로컬 체크포인트를 먼저 준비한다. 모델 로딩·Korean 품질·지연 검증 전 활성화 금지. 별도 가상환경 또는 명시적 의존성 설치가 필요하다.
7. Agent 도구·재개·취소, 문서 버전, CRUD, 전체 5개 메뉴(라이트·다크·해상도) 수동 검수. 공용 DB를 변경하지 않는 범위에서 수행한다.
8. 승인된 개인 Preview 배포 이후 인증 브라우저 확인. 실제 서버 취소와 제공자 과금 취소는 별도 항목이다.

실측은 자동화된 지표, 실제 자료의 정답 확인, 사람의 시각 검수를 모두 구분한다. 최신 PR CI가 통과하기 전 로컬 작업을 시작할 필요는 없다.
