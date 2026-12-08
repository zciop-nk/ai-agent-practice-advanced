# v4.2 오프라인 통합

- A: local_query는 기존 PDF 품질 게이트를 유지하며 새 청킹 전략과 검색 경로를 연결한다. PDF·문서 텍스트는 로컬에서만 읽는다. 레이아웃 복원 및 LIVE 적재는 아직 미구현.
- B/C: 질문 계획, 기존 Hybrid Retriever 재사용, 보수적 어휘 일치 발췌, 부분/보류, 인용 원문 대조. 의미적 정답·최신 법령 검증을 보장하지 않는다. 기존 Agent 및 /api/query 기본 계약은 유지.
- D: /api/quality/documents와 /api/quality/query는 합성 fixture의 문서 범위 선택을 지원한다. 실제 문서 관리·저장·Agent 체크포인트는 기존 경로 유지, 개인 DB 이관 HOLD.
- E: 기존 pytest에 신규 테스트 추가. 실측 API 비용은 0, 로컬 실행 시간 및 문맥 글자 수 기록. 별도의 held-out 평가 필요.

실행: python -m rag_quality_v4.local_query --pdf PATH --question QUESTION --chunking parent_child

API: POST /api/quality/query {question, strategy, document_ids?}. 이 경로는 LIVE 옵션을 수락하지 않으며 결과는 합성 자료의 발췌만 표시한다.

원문에 없는 질문은 보수적으로 보류할 수 있으며 false negative 가능. 원본 라이브러리와 평가셋의 기본값 변경 없음. 운영 활성화·Merge 금지.

## v4.3 변경

- 오프라인 경로는 LangGraph plan → retrieve → extract → verify → finalize/withhold의 명시적 분기와 단계별 시간 정보를 반환한다. LIVE Agent의 체크포인트·재시도·권한을 대체하지 않는다.
- 원문이 없으면 대조 결과는 null(미실행), 수치 단위가 다른 경우 원문 발췌를 제한한다. 의미적 추론/생성 검증 아님.
- RAG 질의 화면에서 MOCK(연결 확인), OFFLINE(합성 문서 검색), LIVE(기존 승인 경로)를 구분한다. OFFLINE의 문서 목록·검색 전략·질문별 원문/보류·실행 단계 확인 가능.
- 기존 MOCK 응답에서 '교육용 파일럿입니다.' 삭제, 합성 자료 고지와 현장 안전 안내 유지. 고정 스크롤바 여백 제거(실제 스크롤 시 브라우저 기본 동작, Windows 시각 재검증 필요).
- `python -m rag_quality_v4.quality_eval --report NEW.json`: 5개 합성 개발 질문의 판단 결과/시간/문맥량 비교. 실제 LLM 비용, 정답 정확도, 의미 검증 또는 미공개 평가셋 성적이 아님.

## 기존 Agent 경로 보완

MOCK Agent는 v4 질문 계획과 보수적 발췌를 재사용한다. 기존 체크포인트, 제한, 역할 및 도구 권한은 유지한다. 일부 동의어 질문은 과보류될 수 있으며, 합성 개발셋 외 성능은 미확인이다. LIVE 플래너 및 모델 호출 경로는 그대로 유지한다. 공통 답변 검증은 숫자 전체 일치와 지원되는 단위 조합을 확인하고, ABSTAIN의 답변 텍스트를 제한한다. 이는 의미적 사실 검증을 대체하지 않는다. 실제 LIVE 실행은 HOLD.

## PDF 레이아웃 진단과 개인정보 보호

로컬 CLI의 `--repair-layout`은 기존 PDFium 기하학적 분리 글자 검출 결과를 이용해 유일한 일치만 복원하고 원문 오프셋을 기록한다. `--layout-regions`는 원래 텍스트 순서를 보존하면서 줄의 PDF 좌표 및 위쪽 역행 횟수를 보고하고, 고유한 원문 줄에 한해 발췌 좌표를 연결한다. 다단 재정렬·OCR·표/이미지 관계 자동 복원은 미구현. 원본 PDF는 변경하지 않으며 복원 후 품질 게이트 재검사. 로컬 검색과 벤치마크는 LangSmith 외부 추적을 명시적으로 비활성화한다.

## 드롭다운 디자인 시스템

검색 실행 방식·전략·문서 선택의 네이티브 select를 공통 SelectField로 교체. 열린 메뉴, 선택 체크, 호버, 키보드 활성 옵션, 포커스, 비활성, 라이트/다크, 화면 하단에서 위로 열기, 외부 클릭 및 Escape 닫기를 공통 관리한다. Playwright에서 각 열린 메뉴 스크린샷 및 키보드 선택 검증을 추가했다. 실제 Windows/모바일 시각 검수는 별도 진행한다.
