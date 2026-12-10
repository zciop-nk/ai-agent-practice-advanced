import React,{useState,useEffect,useRef} from 'react';
const stateNames={ACTIVE:'현재 검색에 사용',SUPERSEDED:'이전 버전',FAILED:'처리 실패',LOCAL_REQUIRED:'로컬 처리 필요',PENDING:'등록 대기',PROCESSING:'처리 중'};
export default function DocumentVersions({documentId,token}){
 const [data,setData]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const request=useRef(null);
 useEffect(()=>()=>request.current?.abort(),[]);
 if(typeof documentId!=='string'||!documentId||!token)return null;
 async function load(){
  request.current?.abort();
  const c=new AbortController();request.current=c;setBusy(true);setError('');setData(null);
  try{
   const res=await fetch('/api/documents/'+encodeURIComponent(documentId),{signal:c.signal,cache:'no-store',headers:{Authorization:'Bearer '+token}});
   if(!res.ok){if(!c.signal.aborted)setError(res.status===401||res.status===403?'서비스 인증을 확인해 주세요.':res.status===404?'등록 정보를 찾을 수 없어요.':'버전 정보를 불러오지 못했어요.');return}
   const body=await res.json();
   if(!Array.isArray(body.versions))throw Error();
   if(!c.signal.aborted)setData(body.versions);
  }catch{if(!c.signal.aborted)setError('버전 정보를 불러오지 못했어요.')}
  finally{if(!c.signal.aborted)setBusy(false)}
 }
 return <section className="document-versions" aria-label="등록 문서 버전" aria-busy={busy}>
  <h4>문서 버전 이력</h4><p className="field-hint">현재 검색에 사용 중인 버전과 이전 처리 상태를 조회해요. 조회만 하며 등록된 문서는 변경하지 않아요.</p>
  <div className="actions"><button type="button" disabled={busy} onClick={load}>{busy?'버전 확인 중…':data?'버전 새로고침':'버전 이력 보기'}</button></div>
  {error&&<p role="alert">{error}</p>}
  {data&&(!data.length?<p role="status">버전 이력이 없어요.</p>:<ol className="version-list">{data.slice().sort((a,b)=>(b.version||0)-(a.version||0)).map((v,i)=><li key={v.doc_id||i}><strong>버전 {v.version??'—'}</strong><span className="version-state" data-active={v.state==='ACTIVE'}>{stateNames[v.state]||v.state||'상태 미확인'}</span></li>)}</ol>)}
 </section>
}
