# 공개 모델 및 사람 라벨 데이터 비교
- Cross-Encoder: https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (Apache-2.0)
- NLI: https://huggingface.co/MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli (MIT)
- 데이터: https://huggingface.co/datasets/klue/klue (CC-BY-SA-4.0), MRC/NLI validation, 모델 및 데이터 리비전 고정. 원문/모델 가중치를 Git에 저장하지 않으며 결과에 원문을 포함하지 않는다.
- NLI 60건을 라벨 균형 샘플링하여 정확도·혼동행렬·별도 calibration/held-out 기준을 보고한다. MRC 24건(정답 가능/불가능 각 12건)에서 후보 회수 및 실제 Cross-Encoder 재순위, 원문 제공 시 발췌 정답 포함/보류율을 보고한다. 전체 공식 벤치마크 점수나 산업안전 LIVE 성능이 아니다. 모델·데이터 학습 중복 여부 미확인. 자동 운영 승격 없음.
- 별도 CI에서 공개 모델 safetensors만 내려받고 실행한다. 모델 다운로드 또는 의존성 실패 시 CI 실패로 표시한다. 실제 완료 및 결과는 실행 로그에서 확인한다.

## 첫 공개 실측 (8cff840, CI 48492947336)
- MRC 24문항: 정답 가능 12개 중 후보 Hit@8 및 전/후 Hit@4 모두 8/12 (66.7%). 평균 Cross-Encoder 1329.56 ms. 원문 제공 발췌 정답 포함율 0%, 잘못된 보류율 100% (baseline/hybrid). 이는 일반 분야 MRC와 보수적인 안전 발췌 규칙의 불일치이며 운영 답변 정확도로 해석하지 않는다.
- NLI 60문항: 정확도 65%, 모순 20개 중 9개 지지 오분류. 홀드아웃 기본 기준 잘못된 지지 15%, 후보 기준 5%; 지지 재현 80%→70%. 모두 자동 승격 금지.
- 후속 비교: 후보 최대 16개까지 넓힌 재순위와 검토용 원문 발췌 후보를 평가한다. 검토 후보는 답변으로 승격하지 않고 기존 엄격한 보류/검증 정책을 유지한다.
