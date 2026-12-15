# PR #17 재리뷰 및 v9 개선
- main c8bd2a3, PR17 17/17 CI, backend 796/796, 실제 training 253 positive + 128 negative, 96 optimizer steps. Adapted union 42/48 vs 39/48, fresh 12/12 vs 10/12. Gated exact 26/48 unchanged, fresh 6/12 vs 7/12. No promotion.
- P1 answer_budget: query_index=0 누락으로 복합 질문 첫 근거가 제거될 수 있음. 0부터 검사.
- P1 answer_execution/recover: context cap에서 떨어진 원문과 상충 여부가 복구에서 누락. 원본 전체를 검증 경계에 남기고 반환 가능 근거는 실제 프롬프트로 제한.
- P1 reader training: first overflow window 선택은 질문 관련 문맥을 우선하지 않음. 정확한 gold span 또는 annotated impossible 문서 내 질문 관련 window 선택.
- P1 answerability: v8 고정 0/10 threshold는 새 모델에 미보정. train 384건, 별도 train calibration 72건, validation 전체 문서/GUID 제외, 고정 grid 및 utility/risk cap으로 calibration만 최적화. paired/fresh에는 선택된 설정 적용만. 목표 미달 시 별도 기록. 기존 비교 방식도 유지.
- 테스트 5개, public CI 전용 학습; 모델 미배포. 검증 완료 전 성능 개선 주장 금지. 실측 LIVE/800 tokens/3 seconds, 독립 PDF/UI 검수 여전히 필요. 전체 서비스 보안 인증 아님.
