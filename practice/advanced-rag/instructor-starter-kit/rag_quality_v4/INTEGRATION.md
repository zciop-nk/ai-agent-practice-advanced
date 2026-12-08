# v4.2 오프라인 통합

- A: local_query는 기존 PDF 품질 게이트를 유지하며 새 청킹 전략과 검색 경로를 연결한다. PDF·문서 텍스트는 로컬에서만 읽는다. 레이아웃 복원 및 LIVE 적재는 아직 미구현.
- B/C: 질문 계획, 기존 Hybrid Retriever 재사용, 보수적 어휘 일치 발췌, 부분/보류, 인용 원문 대조. 의미적 정답·최신 법령 검증을 보장하지 않는다. 기존 Agent 및 /api/query 기본 계약은 유지.
- D: /api/quality/documents와 /api/quality/query는 합성 fixture의 문서 범위 선택을 지원한다. 실제 문서 관리·저장·Agent 체크포인트는 기존 경로 유지, 개인 DB 이관 HOLD.
- E: 기존 pytest에 신규 테스트 추가. 실측 API 비용은 0, 로컬 실행 시간 및 문맥 글자 수 기록. 별도의 held-out 평가 필요.

실행: python -m rag_quality_v4.local_query --pdf PATH --question QUESTION --chunking parent_child

API: POST /api/quality/query {question, strategy, document_ids?}. 이 경로는 LIVE 옵션을 수락하지 않으며 결과는 합성 자료의 발췌만 표시한다.

원문에 없는 질문은 보수적으로 보류할 수 있으며 false negative 가능. 원본 라이브러리와 평가셋의 기본값 변경 없음. 운영 활성화·Merge 금지.
