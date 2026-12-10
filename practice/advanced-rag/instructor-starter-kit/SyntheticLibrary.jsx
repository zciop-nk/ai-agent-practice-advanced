import React,{useState,useEffect} from 'react';
import SelectField from './SelectField.jsx';
export default function SyntheticLibrary(){
 const [open,setOpen]=useState(false),[docs,setDocs]=useState([]),[id,setId]=useState(''),[detail,setDetail]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[retry,setRetry]=useState(0);
 useEffect(()=>{
  if(!open)return;const c=new AbortController();setBusy(true);setError('');setDocs([]);setId('');setDetail(null);
  fetch('/api/quality/documents',{signal:c.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(r=>{if(!c.signal.aborted){if(!Array.isArray(r.documents))throw Error();setDocs(r.documents);setId(r.documents[0]?.id||'')}}).catch(()=>{if(!c.signal.aborted)setError('문서 목록을 가져오지 못했어요.')}).finally(()=>{if(!c.signal.aborted)setBusy(false)});
  return()=>c.abort()
 },[open,retry]);
 useEffect(()=>{
  if(!open||!id)return;const c=new AbortController();setBusy(true);setError('');setDetail(null);
  fetch('/api/quality/documents/'+encodeURIComponent(id),{signal:c.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(r=>{if(!c.signal.aborted){if(!Array.isArray(r.chunks))throw Error();setDetail(r)}}).catch(()=>{if(!c.signal.aborted)setError('문서 내용을 가져오지 못했어요.')}).finally(()=>{if(!c.signal.aborted)setBusy(false)});
  return()=>c.abort()
 },[open,id,retry]);
 return <section className="library-section" aria-label="합성 문서 라이브러리">
  <div className="library-heading"><div><h2>검색용 합성 문서</h2><p>OFFLINE에서 사용하는 읽기 전용 자료를 확인할 수 있어요. 등록한 실제 PDF와 분리됩니다.</p></div><button type="button" aria-expanded={open} aria-controls="synthetic-library-body" onClick={()=>setOpen(x=>!x)}>{open?'목록 닫기':'문서 목록 보기'}</button></div>
  <div id="synthetic-library-body" hidden={!open}>
   {open&&<div className="library-body">
    <p className="library-notice">합성 자료는 실제 법령이나 안전 기준이 아닙니다.</p>
    {docs.length>0&&<SelectField id="library-document" label="문서 선택" value={id} disabled={busy} options={docs.map(d=>({value:d.id,label:d.source}))} onChange={v=>{setId(v);setDetail(null)}}/>}
    {busy&&<p role="status" className="working">문서 확인 중…</p>}
    {error&&<div role="alert"><p>{error}</p><button type="button" onClick={()=>setRetry(n=>n+1)}>다시 불러오기</button></div>}
    {!busy&&!error&&!docs.length&&<p className="field-hint">사용 가능한 합성 문서가 없어요.</p>}
    {detail&&<><div className="library-meta"><strong>{detail.document.source}</strong><span>{detail.document.pages?.length||0}페이지 · {detail.chunks.length}개 청크</span></div><ol className="library-chunks">{detail.chunks.map((c,i)=><li key={c.id}><details><summary>{c.page}페이지 · 청크 {i+1}</summary><div className="source-preview-body">{c.content}</div></details></li>)}</ol></>}
   </div>}
  </div>
 </section>
}
