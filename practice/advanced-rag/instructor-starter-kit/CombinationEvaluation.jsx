import React,{useState,useRef,useEffect} from 'react';
const labels={vector:'Vector',full_hybrid:'전체 Hybrid',strict_rewrite:'재작성·엄격 필터',adaptive:'Adaptive Top-K',adaptive_strict:'Adaptive + 엄격 필터',linked_hop:'참조 연결 검색'};
const datasets={development:'기존 개발 문항',challenge:'도전 문항',linked:'참조 연결 문항'};
export default function CombinationEvaluation(){
 const [report,setReport]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[dataset,setDataset]=useState('challenge');
 const request=useRef(null);
 useEffect(()=>()=>request.current?.abort(),[]);
 async function run(){
  request.current?.abort();const c=new AbortController();request.current=c;setBusy(true);setError('');setReport(null);
  try{const r=await fetch('/api/quality/combination-evaluate',{signal:c.signal});if(!r.ok)throw Error();
   const v=await r.json();if(v.mode!=='OFFLINE'||!v.sets?.challenge||v.live_promotion_allowed!==false)throw Error();
   if(!c.signal.aborted)setReport(v);
  }catch{if(!c.signal.aborted)setError('검색 조합을 비교하지 못했어요. 다시 시도해 주세요.')}
  finally{if(!c.signal.aborted)setBusy(false)}
 }
 const pct=v=>typeof v==='number'?(v*100).toFixed(1)+'%':'—';
 const num=v=>typeof v==='number'?v.toFixed(1):'—';
 const selected=report?.sets?.[dataset];
 return <section className="retrieval-evaluation" aria-label="검색 기능 조합 비교" aria-busy={busy}>
  <h4>검색 기능 조합 비교</h4><p className="field-hint">재작성, 관련성 필터, 근거 개수, 참조 연결을 같은 합성 자료에서 비교해요.</p>
  <div className="actions"><button type="button" disabled={busy} onClick={run}>{busy?'비교 중…':'검색 기능 조합 비교하기'}</button>{busy&&<button type="button" onClick={()=>{request.current?.abort();setBusy(false)}}>결과 기다리기 중단</button>}</div>
  {error&&<p role="alert">{error}</p>}
  {report&&<><div role="group" aria-label="평가 자료 선택" className="quality-filter">{Object.entries(datasets).map(([k,v])=><button key={k} type="button" aria-pressed={dataset===k} onClick={()=>setDataset(k)}>{v}</button>)}</div>
   <div className="retrieval-policy-grid">{Object.entries(selected||{}).map(([k,v])=><section key={k} className="retrieval-policy-card"><h5>{labels[k]||k}</h5><dl><div><dt>근거 회수율</dt><dd>{pct(v.recall)}</dd></div><div><dt>범위 밖 반환율</dt><dd>{pct(v.negative_return_rate)}</dd></div><div><dt>평균 근거 수</dt><dd>{num(v.mean_selected)}</dd></div><div><dt>평균 질의 수</dt><dd>{num(v.mean_searches)}</dd></div><div><dt>평균 벡터 검색 수</dt><dd>{num(v.mean_vector_searches)}</dd></div><div><dt>평균 키워드 검색 수</dt><dd>{num(v.mean_keyword_searches)}</dd></div><div><dt>정상 질문 빈 검색률</dt><dd>{pct(v.positive_empty_retrieval_rate)}</dd></div></dl></section>)}</div>
   <p className="field-hint">정책별 근거 개수가 달라 @K 지표를 직접 순위로 해석하지 않아요. 실제 답변 평가 및 운영 자동 승격은 하지 않습니다.</p></>}
 </section>
}
