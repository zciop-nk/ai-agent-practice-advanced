import React,{useState,useRef,useEffect} from 'react';
export default function AnswerEvaluation(){
 const [report,setReport]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const request=useRef(null);
 useEffect(()=>()=>request.current?.abort(),[]);
 async function run(){
  request.current?.abort();const c=new AbortController();request.current=c;
  setBusy(true);setError('');setReport(null);
  try{const r=await fetch('/api/quality/answer-evaluate',{signal:c.signal});if(!r.ok)throw Error();
   const data=await r.json();if(data.mode!=='OFFLINE'||!data.strategies?.baseline||!data.strategies?.hybrid)throw Error();
   if(!c.signal.aborted)setReport(data);
  }catch{if(!c.signal.aborted)setError('답변 평가를 가져오지 못했어요.');}
  finally{if(!c.signal.aborted)setBusy(false);}
 }
 return <section className="answer-eval" aria-label="답변 판정 평가" aria-busy={busy}>
  <h4>답변 판정 평가</h4><p className="field-hint">별도 합성 문항의 기대 판정, 필수 사실, 금지 사실 및 출처를 함께 검사해요. 실제 모델은 호출하지 않아요.</p>
  <div className="actions"><button type="button" disabled={busy} onClick={run}>답변 판정 평가하기</button>{busy&&<button type="button" onClick={()=>{request.current?.abort();setBusy(false)}}>기다리기 중단</button>}</div>
  {error&&<p role="alert">{error}</p>}
  {report&&<><div className="quality-comparison">{[['Vector',report.strategies.baseline],['Hybrid',report.strategies.hybrid]].map(([name,s])=><section className="quality-compare-card" key={name}><h4>{name}</h4><strong>{s.passed}<small> / {s.cases}</small></strong><p className="field-hint">판정 및 정답 기준 일치</p><p>잘못된 보류 {s.false_abstentions}건</p><ul>{(s.results||[]).filter(x=>!x.status_match||!x.rubric_pass).map(x=><li key={x.case}>{x.case} · 재검토 필요</li>)}</ul></section>)}</div><p role="note">합성 문항 결과는 실제 산업안전 답변의 정확도나 운영 승격을 보장하지 않아요.</p></>}
 </section>
}
