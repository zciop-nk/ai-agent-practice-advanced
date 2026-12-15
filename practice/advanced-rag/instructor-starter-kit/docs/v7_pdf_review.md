# v7 브라우저 로컬 PDF 위치 검토
로컬 질의의 --layout-regions --review-output 새파일.json 옵션은 동일 PDF 스냅샷을 PDFium으로 렌더링하고 실제 좌표를 이미지 좌표로 변환한다. 원본과 검색 출처가 동일하고 source_excerpt 내 문구가 일치할 때만 브라우저가 로컬 JSON의 강조 위치를 표시한다. PNG 외부 URL/HTML 사용 없음, 업로드 없음. 로컬 JSON은 서명된 진본 증명이 아니며 원본 및 실제 시각 검수는 별도 필요. 기존 PDF 사본 기능은 유지한다.
