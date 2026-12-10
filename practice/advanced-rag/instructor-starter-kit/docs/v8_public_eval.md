# 공개 모델 및 사람 라벨 데이터 비교
- Cross-Encoder: https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (Apache-2.0)
- NLI: https://huggingface.co/MoritzLaurer/multilingual-MiniLMv2-L6-mnli-xnli (MIT)
- 데이터: https://huggingface.co/datasets/klue/klue (CC-BY-SA-4.0), MRC/NLI validation, 모델 및 데이터 리비전 고정. 원문/모델 가중치를 Git에 저장하지 않으며 결과에 원문을 포함하지 않는다.
- NLI 60건을 라벨 균형 샘플링하여 정확도·혼동행렬·별도 calibration/held-out 기준을 보고한다. MRC 24건(정답 가능/불가능 각 12건)에서 후보 회수 및 실제 Cross-Encoder 재순위, 원문 제공 시 발췌 정답 포함/보류율을 보고한다. 전체 공식 벤치마크 점수나 산업안전 LIVE 성능이 아니다. 모델·데이터 학습 중복 여부 미확인. 자동 운영 승격 없음.
- 별도 CI에서 공개 모델 safetensors만 내려받고 실행한다. 모델 다운로드 또는 의존성 실패 시 CI 실패로 표시한다. 실제 완료 및 결과는 실행 로그에서 확인한다.
