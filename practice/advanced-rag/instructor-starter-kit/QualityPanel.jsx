import React,{useState} from 'react';
const names={ANSWER:'원문 발췌',PARTIAL:'일부 근거',ABSTAIN:'보류'};
const mean=(rows,key)=>rows.length?Math.round(rows.reduce((n,r)=>n+(r[key]||0),0)/rows.length):null;
export default function QualityPanel(){
 const [result,setResult]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[filter,setFilter]=useState('all');
 async function run(){
  setBusy(true);setError('');setResult(null);setFilter('all');
  try{const r=await fetch('/api/quality/evaluate');if(!r.ok)throw Error('HTTP '+r.status);const v=await r.json();if(!Array.isArray(v.baseline?.cases)||!Array.isArray(v.hybrid?.cases))throw Error('응답 형식 오류');setResult(v)}
  catch(e){setError('평가 결과를 가져오지 못했어요. 다시 실행해 주세요.')}
  finally{setBusy(false)}
 }
 const base=result?.baseline,hybrid=result?.hybrid;
 const cases=(hybrid?.cases||[]).map(h=>({h,b:base.cases.find(b=>b.case===h.case)}));
 const visible=cases.filter(({h,b})=>filter==='all'||!h.passed||!b?.passed);
 return <section id="quality" className="lab-panel"><div className="panel-body">
  <div className="task-form"><header className="pane-heading"><h2>검색 품질 비교</h2></header>
   <p className="field-hint">같은 합성 문서와 개발 질문을 Vector 및 Hybrid 전략으로 실행하고 비교합니다.</p>
   <dl className="quality-definition"><div><dt>평가 범위</dt><dd>고정 개발 질문 · 판정 일치 여부</dd></div><div><dt>검색 방식</dt><dd>로컬 문자 기반 임베딩</dd></div><div><dt>외부 모델·DB</dt><dd>사용하지 않음</dd></div><div><dt>실제 답변 정확도</dt><dd>이 평가에서 측정하지 않음</dd></div></dl>
   <div className="actions"><button type="button" className="primary" disabled={busy} onClick={run}>{busy?'평가 실행 중…':result?'다시 평가하기':'평가 실행하기'}</button></div>
   <p className="quality-footnote">실행 시간은 서버 환경에 따라 달라질 수 있으며 토큰 비용과 동일한 지표가 아닙니다.</p>
  </div>
  <div className="result-pane" data-empty={!result&&!busy&&!error} aria-busy={busy}><header className="pane-heading"><h3>비교 결과</h3></header>
   {busy&&<p className="working" role="status">두 검색 전략을 평가하고 있습니다…</p>}
   {error&&<p role="alert">{error}</p>}
   {!busy&&!error&&!result&&<div className="empty-result"><div className="empty-copy"><strong>평가를 실행해 보세요</strong><p>전략별 판정 일치 수, 문맥량, 실행 시간과 실패한 질문을 확인할 수 있어요.</p></div></div>}
   {result&&<div className="result-content">
    <p role="status" data-tone={hybrid.passed?'success':'warning'}>{hybrid.passed?'Hybrid 개발 판정 기준 통과':'Hybrid 개발 판정 기준 미충족'}<span className="http-label">외부 호출 {result.external_calls}회</span></p>
    <div className="quality-comparison">{[['Vector',base],['Hybrid',hybrid]].map(([label,r])=><section key={label} className="quality-compare-card"><h4>{label}</h4><strong>{r.correct}<small> / {r.total}</small></strong><p className="field-hint">기대 판정 일치</p><div className="quality-meter"><span style={{width:(r.total?100*r.correct/r.total:0)+'%'}}/></div><dl><div><dt>평균 문맥</dt><dd>{mean(r.cases,'context_chars')??'—'}자</dd></div><div><dt>평균 실행</dt><dd>{mean(r.cases,'elapsed_ms')??'—'}ms</dd></div></dl></section>)}</div>
    <section><div className="quality-section-head"><h4>문항별 비교</h4><div className="quality-filter" role="group" aria-label="평가 결과 필터">{[['all','전체'],['failed','불일치']].map(([v,label])=><button type="button" key={v} aria-pressed={filter===v} onClick={()=>setFilter(v)}>{label}</button>)}</div></div>
    {visible.length?<ol className="quality-case-list">{visible.map(({h,b})=><li key={h.case}><strong>{h.question||h.case}</strong><p className="field-hint">기대 판정 · {names[h.expected]||h.expected}</p><div className="quality-case-states">{[['Vector',b],['Hybrid',h]].map(([label,r])=><span key={label} data-pass={r?.passed===true}>{label} · {names[r?.actual]||r?.actual||'미실행'} · {r?.passed?'일치':'불일치'}</span>)}</div></li>)}</ol>:<p className="field-hint">선택한 범위에 불일치 문항이 없어요.</p>}</section>
    <p role="note">합성 개발셋의 판정 비교이며, 실제 문서 정답 정확도·의미 검증·LIVE 성능을 보장하지 않습니다.</p>
   </div>}
  </div>
 </div></section>
}
