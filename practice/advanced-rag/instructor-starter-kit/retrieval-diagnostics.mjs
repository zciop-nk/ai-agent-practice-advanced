export function diagnoseCase(item){
 const m=item?.metrics;
 if(!m||typeof m!=='object')return [];
 if(m.hit==null)return m.returned_any===true?['NEGATIVE_RETURN']:[];
 const codes=[];
 if(m.hit===0)codes.push('MISSING_GOLD');
 else if(typeof m.recall==='number'&&m.recall<1)codes.push('PARTIAL_RECALL');
 if(m.hit===1&&typeof m.mrr==='number'&&m.mrr<1)codes.push('LOW_FIRST_RANK');
 return codes;
}
export const diagnosticLabels={
 NEGATIVE_RETURN:['범위 밖 질문에도 검색 결과 반환','관련성 필터와 답변 보류 판단을 따로 점검하세요.'],
 MISSING_GOLD:['상위 검색 결과에 기대 근거 없음','문서 색인, 청킹, 검색어 및 후보 범위를 확인하세요.'],
 PARTIAL_RECALL:['기대 근거 일부 누락','질문 분해와 근거 개수, 중복 제거 조건을 확인하세요.'],
 LOW_FIRST_RANK:['첫 번째 기대 근거 순위 낮음','키워드 가중치와 재정렬 정책을 비교하세요.']
};
