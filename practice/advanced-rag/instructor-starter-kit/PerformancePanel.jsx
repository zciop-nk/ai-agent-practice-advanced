import React,{useRef,useState} from 'react';
import {BASELINE,usageSummary,readComparison} from './performance-summary.mjs';
const num=n=>n==null?'미측정':n.toLocaleString('ko-KR',{maximumFractionDigits:1});
const sec=n=>n==null?'미측정':(n/1000).toFixed(2)+'초';
function Cell({label,value,hint}){return <div><dt>{label}</dt><dd>{value}{hint&&<small>{hint}</small>}</dd></div>}
export function LivePerformance({body}){
 const u=usageSummary(body);
 if(!u)return null;
 return <section className="performance-panel" aria-label="실제 실행 성능">
  <h4>이번 실행 성능</h4>
  {body.usage?.answer_policy?.chat_budget?.status==='ESTIMATE_EXCEEDS'&&<p role="note">800토큰 예산 예상 초과로 모델 호출을 중단했어요. 근거 부족과는 다른 상태예요.</p>}
  <dl className="performance-grid"><Cell label="총 사용 토큰 (채팅)" value={num(u.total)} hint={u.budgetHeld?'예산 보류 · 목표 달성 아님':u.cache?'캐시 적중 · 비교 제외':u.noGeneration?'모델 호출 없음 · 생성 비교 제외':u.under===null?'사용량 미확인':u.under?'800 이하':'800 초과'}/><Cell label="서버 응답 시간" value={sec(u.ms)}/><Cell label="입력 / 출력" value={num(u.input)+' / '+num(u.output)}/><Cell label="추론 토큰 (출력에 포함)" value={num(u.reasoning)}/></dl>
  <p className="field-hint">임베딩 토큰 제외. {u.cache?'답변 캐시 적중 · 신규 생성과 직접 비교할 수 없어요.':'정답 품질과 동일 조건의 A/B 비교는 품질 평가에서 확인해요.'}</p>
 </section>
}
export function PerformanceComparison(){
 const [report,setReport]=useState(null),[error,setError]=useState(''),[fileName,setFileName]=useState(''),seq=useRef(0);
 async function load(e){
   const id=++seq.current,file=e.target.files?.[0];e.target.value='';setReport(null);setError('');setFileName('');
   if(!file)return;
   try{
     if(file.size>1024*1024)throw Error('size');
     const data=readComparison(JSON.parse(await file.text()));
     if(id===seq.current){setReport(data);setFileName(file.name);}
   }catch{if(id===seq.current)setError('비교 보고서를 확인할 수 없어요. v10 LIVE 비교 JSON을 선택해 주세요.')}
 }
 return <section className="performance-panel" aria-label="LIVE 성능 비교">
  <h4>LIVE 성능 비교</h4><p className="field-hint">기존 1회 실측값 · 목표 총 800토큰. 동일 조건 비교와 구분합니다.</p>
  <dl className="performance-grid"><Cell label="기존 총 토큰" value="2,921"/><Cell label="기존 응답 시간" value="13.03초"/><Cell label="목표 총 토큰" value={num(BASELINE.target)}/><Cell label="검증 결과" value={report?report.status==='COMPARABLE'?'비교 가능':'판정 보류':'미측정'}/></dl>
  <div className="performance-file"><span>로컬 LIVE 비교 보고서</span><div className="performance-picker">
   <input id="performance-report-file" className="visually-hidden" aria-label="로컬 LIVE 비교 보고서" type="file" accept=".json,application/json" onChange={load}/>
   <label htmlFor="performance-report-file" className="performance-picker-trigger">보고서 선택</label>
   <span className="field-hint" title={fileName}>{fileName||'선택된 파일 없음'}</span>
  </div></div>
  <p className="field-hint">파일은 브라우저 안에서 읽으며 서버로 전송하지 않아요. 보고서가 실제 실측인지 원문을 독립 검증하지는 않아요.</p>
  {error&&<p role="alert">{error}</p>}
  {report&&<><p role="status" data-tone={report.target==='PASS'?'success':report.target==='FAIL'?'error':'warning'}>800토큰 및 라벨 기준 · {report.passed}/{report.requests}건 · {report.target==='PASS'?'통과':report.target==='FAIL'?'미충족':'보류'}</p>
  {[['정답 가능',report.positive],['답변 보류',report.abstain]].filter(([,g])=>g).map(([label,g])=><div key={label} className="performance-group"><h5>{label} · {g.requests}건</h5><dl className="performance-grid">{[['기준',g.baseline],['개선',g.candidate]].map(([name,s])=><Cell key={name} label={name+' · 중앙값'} value={num(s.tokens)+' tokens / '+sec(s.ms)} hint={'라벨 통과 '+s.correct+'/'+g.requests}/>)}</dl></div>)}
  <button type="button" onClick={()=>{seq.current++;setReport(null);setError('');setFileName('')}}>보고서 지우기</button></>}
 </section>
}
