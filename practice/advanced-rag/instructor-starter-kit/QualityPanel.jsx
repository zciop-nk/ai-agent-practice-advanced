import {PerformanceComparison} from './PerformancePanel.jsx';
import React,{useState,useRef,useEffect} from 'react';
import {diagnoseCase,diagnosticLabels} from './retrieval-diagnostics.mjs';
import CombinationEvaluation from './CombinationEvaluation.jsx';
import AnswerEvaluation from './AnswerEvaluation.jsx';
const names={ANSWER:'원문 발췌',PARTIAL:'일부 근거',ABSTAIN:'보류'};
const mean=(rows,key)=>rows.length?Math.round(rows.reduce((n,r)=>n+(r[key]||0),0)/rows.length):null;
const policyNames={vector:'Vector',candidate_hybrid:'후보 Hybrid',candidate_hybrid_filtered:'후보 Hybrid + 필터',full_hybrid:'전체 Hybrid',full_hybrid_filtered:'전체 Hybrid + 필터'};
function RetrievalDiagnosis({report}){
 const [policy,setPolicy]=useState('vector'),[expanded,setExpanded]=useState(false);
 const selected=report.policies[policy]||report.policies.vector;
 const cases=(selected.cases||[]).flatMap(c=>diagnoseCase(c).map(code=>({case:c.case,code})));
 return <section className="retrieval-diagnosis" aria-label="검색 실패 증상">
  <h5>검색 실패 증상 및 다음 점검</h5>
  <div className="quality-filter diagnosis-filter" role="group" aria-label="진단할 검색 전략">{Object.keys(report.policies).map(key=><button type="button" key={key} aria-pressed={policy===key} onClick={()=>{setPolicy(key);setExpanded(false)}}>{policyNames[key]||key}</button>)}</div>
  {!Array.isArray(selected.cases)?<p className="field-hint">문항별 진단 데이터가 없어요.</p>:cases.length?<ol className="diagnosis-list">{(expanded?cases:cases.slice(0,5)).map((c,i)=><li key={i}><strong>{diagnosticLabels[c.code][0]}</strong><p className="field-hint">{c.case} · {diagnosticLabels[c.code][1]}</p></li>)}</ol>:<p role="status">이 개발셋에서 정의된 검색 실패 증상이 발견되지 않았어요.</p>}
  {cases.length>5&&<button type="button" aria-expanded={expanded} onClick={()=>setExpanded(v=>!v)}>{expanded?"진단 접기":`진단 ${cases.length-5}건 더 보기`}</button>}
  <p className="field-hint">관측된 지표에 따른 점검 제안입니다. 실패의 실제 원인을 확정하지 않습니다.</p>
 </section>
}
function RetrievalEvaluation(){
 const [report,setReport]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const request=useRef(null);
 useEffect(()=>()=>request.current?.abort(),[]);
 async function run(){
  request.current?.abort();
  const c=new AbortController();request.current=c;setBusy(true);setError('');setReport(null);
  try{
   const response=await fetch('/api/quality/retrieval-evaluate',{signal:c.signal});
   if(!response.ok)throw Error();
   const data=await response.json();
   if(data.mode!=='OFFLINE'||!data.policies?.vector?.metrics||!data.promotion_gate)throw Error();
   if(!c.signal.aborted)setReport(data);
  }catch{if(!c.signal.aborted)setError('검색 순위 평가를 가져오지 못했어요.');}
  finally{if(!c.signal.aborted)setBusy(false);}
 }
 function cancel(){request.current?.abort();setBusy(false);}
 const fmt=n=>typeof n==='number'&&Number.isFinite(n)?n.toFixed(3):'—';
 return <section className="retrieval-evaluation" aria-label="검색 순위 평가" aria-busy={busy}>
  <h4>검색 순위 평가</h4><p className="field-hint">동일 합성 개발 질문으로 5개 검색 정책을 비교해요. 실제 DB나 모델 호출은 없어요.</p>
  <div className="actions"><button type="button" disabled={busy} onClick={run}>{busy?'검색 순위 평가 중…':'검색 순위 평가하기'}</button>{busy&&<button type="button" onClick={cancel}>결과 기다리기 중단</button>}</div>
  {error&&<p role="alert">{error}</p>}
  {report&&<><p role="status">개발 질문 {report.case_count}개 · 외부 호출 {report.external_calls}회</p><div className="retrieval-policy-grid">{Object.entries(report.policies).map(([key,value])=><section className="retrieval-policy-card" key={key}><h5>{policyNames[key]||key}</h5><dl>{[['Recall@4',value.metrics.recall],['MRR@4',value.metrics.mrr],['nDCG@4',value.metrics.ndcg],['범위 밖 검색 반환율',value.negative_return_rate]].map(([label,n])=><div key={label}><dt>{label}</dt><dd>{fmt(n)}</dd></div>)}</dl><p className="field-hint">{key==='vector'?'비교 기준':report.promotion_gate[key]?.eligible_on_development_fixtures?'개발 비교 기준 충족':'개발 비교 기준 미충족'}</p></section>)}</div><p className="field-hint">검색 반환율은 답변 보류율과 다릅니다. 개발 평가만으로 LIVE 정책을 자동 변경하지 않습니다.</p><RetrievalDiagnosis report={report}/></>}
 </section>;
}
export default function QualityPanel(){
 const [result,setResult]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[filter,setFilter]=useState('all'),[page,setPage]=useState(0);
 const request=useRef(null);
 useEffect(()=>()=>request.current?.abort(),[]);
 async function run(){
  request.current?.abort();const c=new AbortController();request.current=c;
  setBusy(true);setError('');setResult(null);setFilter('all');setPage(0);
  try{const r=await fetch('/api/quality/evaluate',{signal:c.signal});if(!r.ok)throw Error('HTTP '+r.status);const v=await r.json();if(!Array.isArray(v.baseline?.cases)||!Array.isArray(v.hybrid?.cases))throw Error('응답 형식 오류');if(!c.signal.aborted)setResult(v)}
  catch(e){if(!c.signal.aborted)setError('평가 결과를 가져오지 못했어요. 다시 실행해 주세요.')}
  finally{if(!c.signal.aborted)setBusy(false)}
 }
 const base=result?.baseline,hybrid=result?.hybrid;
 const cases=(hybrid?.cases||[]).map(h=>({h,b:base.cases.find(b=>b.case===h.case)}));
 const visible=cases.filter(({h,b})=>filter==='all'||!h.passed||!b?.passed);
 const size=5, pages=Math.max(1,Math.ceil(visible.length/size)), current=Math.min(page,pages-1), shown=visible.slice(current*size,(current+1)*size);
 return <section id="quality" className="lab-panel"><div className="panel-body">
  <div className="task-form"><header className="pane-heading"><h2>검색 품질 비교</h2></header>
   <p className="field-hint">같은 합성 문서와 개발 질문을 Vector 및 Hybrid 전략으로 실행하고 비교합니다.</p>
   <dl className="quality-definition"><div><dt>평가 범위</dt><dd>고정 개발 질문 · 판정 일치 여부</dd></div><div><dt>검색 방식</dt><dd>로컬 문자 기반 임베딩</dd></div><div><dt>외부 모델·DB</dt><dd>사용하지 않음</dd></div><div><dt>실제 답변 정확도</dt><dd>이 평가에서 측정하지 않음</dd></div></dl>
   <div className="actions"><button type="button" className="primary" disabled={busy} onClick={run}>{busy?'평가 실행 중…':result?'다시 평가하기':'평가 실행하기'}</button>{busy&&<button type="button" onClick={()=>{request.current?.abort();setBusy(false)}}>결과 기다리기 중단</button>}</div>
   <p className="quality-footnote">실행 시간은 서버 환경에 따라 달라질 수 있으며 토큰 비용과 동일한 지표가 아닙니다.</p>
   <nav className="quality-jump" aria-label="평가 영역 바로가기">{[["quality-search-title","검색 품질"],["quality-answer-title","답변 품질"],["quality-live-title","실제 실행 성능"]].map(([id,label])=><button type="button" key={id} onClick={()=>{const target=document.getElementById(id);target?.focus({preventScroll:true});target?.scrollIntoView({block:"start"});}}>{label} <span aria-hidden="true">↘</span></button>)}</nav>
  </div>
  <div className="result-pane" data-empty={!result&&!busy&&!error} aria-busy={busy}><header className="pane-heading"><h3>비교 결과</h3></header>
   {busy&&<p className="working" role="status">두 검색 전략을 평가하고 있습니다…</p>}
   {error&&<p role="alert">{error}</p>}
   {!busy&&!error&&!result&&<div className="empty-result"><div className="empty-copy"><strong>평가를 실행해 보세요</strong><p>전략별 판정 일치 수, 문맥량, 실행 시간과 실패한 질문을 확인할 수 있어요.</p></div></div>}
   {result&&<div className="result-content">
    <p role="status" data-tone={hybrid.passed?'success':'warning'}>{hybrid.passed?'Hybrid 개발 판정 기준 통과':'Hybrid 개발 판정 기준 미충족'}<span className="http-label">외부 호출 {result.external_calls}회</span></p>
    <div className="quality-comparison">{[['Vector',base],['Hybrid',hybrid]].map(([label,r])=><section key={label} className="quality-compare-card"><h4>{label}</h4><strong>{r.correct}<small> / {r.total}</small></strong><p className="field-hint">기대 판정 일치</p><div className="quality-meter"><span style={{width:(r.total?100*r.correct/r.total:0)+'%'}}/></div><dl><div><dt>평균 문맥</dt><dd>{mean(r.cases,'context_chars')??'—'}자</dd></div><div><dt>평균 실행</dt><dd>{mean(r.cases,'elapsed_ms')??'—'}ms</dd></div></dl></section>)}</div>
    <section><div className="quality-section-head"><h4>문항별 비교</h4><div className="quality-filter" role="group" aria-label="평가 결과 필터">{[['all','전체'],['failed','불일치']].map(([v,label])=><button type="button" key={v} aria-pressed={filter===v} onClick={()=>{setFilter(v);setPage(0)}}>{label}</button>)}</div></div>
    {visible.length?<ol className="quality-case-list" start={current*size+1}>{shown.map(({h,b})=><li key={h.case}><strong>{h.question||h.case}</strong><p className="field-hint">기대 판정 · {names[h.expected]||h.expected}</p><div className="quality-case-states">{[['Vector',b],['Hybrid',h]].map(([label,r])=><span key={label} data-pass={r?.passed===true}>{label} · {names[r?.actual]||r?.actual||'미실행'} · {r?.passed?'일치':'불일치'}</span>)}</div></li>)}</ol>:<p className="field-hint">선택한 범위에 불일치 문항이 없어요.</p>}
    {pages>1&&<div className="quality-pagination" role="group" aria-label="문항 페이지"><button type="button" disabled={current===0} onClick={()=>setPage(current-1)}>이전</button><span role="status">{current+1} / {pages} 페이지 · {visible.length}문항</span><button type="button" disabled={current+1===pages} onClick={()=>setPage(current+1)}>다음</button></div>}</section>
    <p role="note">합성 개발셋의 판정 비교이며, 실제 문서 정답 정확도·의미 검증·LIVE 성능을 보장하지 않습니다.</p>
   </div>}
   <section className="quality-domain" aria-labelledby="quality-search-title"><h4 id="quality-search-title" tabIndex={-1}>검색 품질</h4><p className="field-hint">검색 순위와 검색 기능 조합을 비교해요.</p><RetrievalEvaluation/><CombinationEvaluation/></section>
   <section className="quality-domain" aria-labelledby="quality-answer-title"><h4 id="quality-answer-title" tabIndex={-1}>답변 품질</h4><p className="field-hint">기대 판정과 필수 사실, 출처를 검토해요.</p><AnswerEvaluation/></section>
   <section className="quality-domain" aria-labelledby="quality-live-title"><h4 id="quality-live-title" tabIndex={-1}>실제 실행 성능</h4><p className="field-hint">실제 비교 보고서에서 토큰과 응답 시간을 확인해요.</p><PerformanceComparison/></section>
  </div>
 </div></section>
}
