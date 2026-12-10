# 개인 스키마 부모 레코드 저장
`python -m scripts.personal_parents`는 연결 없는 계획 표시. 실제 적용은 개인 스키마 소유자 권한으로 `--apply-personal`을 명시한 경우에만 가능하다. 기존 테이블/RPC/인용 ID 및 공용 스키마는 변경하지 않는다.
`python -m scripts.ingest <PDF> --dry-run --parent-records`로 계획 검토 후 별도 승인 시에만 `--approved --parent-records`로 등록한다. 모든 임베딩 확보 후 자식과 독립 부모 레코드를 단일 DB 트랜잭션으로 저장한다. 부모는 실제 겹침을 확인한 동일 원본 페이지의 자식 두 개로 구성하고 원문 자식 ID를 인용한다. FK로 자식 삭제 시 관계 삭제, 미참조 부모는 해당 문서 재등록 시 정리한다. 레거시 문서의 활성 버전 전환은 기존 계약에 없으므로 자동 삭제·버전 전환하지 않는다. Supabase 온라인 운영 등록은 변경하지 않는다.
RAG_PERSONAL_STORED_PARENTS=1은 위 마이그레이션·등록 이후 선택적으로 설정한다. 실제 개인 DB에는 이 변경을 실행하지 않았다.
