import React,{useEffect,useRef,useState} from 'react';
import {sourceCandidates,matchingPages,pdfHash} from './source-pdf.mjs';
export default function SourcePdfAccess({sources}){
 const [verified,setVerified]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const generation=useRef(0);
 useEffect(()=>()=>{generation.current++},[]);
 useEffect(()=>()=>{if(verified?.url)URL.revokeObjectURL(verified.url)},[verified]);
 if(!sourceCandidates(sources).length)return null;
 async function choose(e){
  const file=e.target.files?.[0];e.target.value='';
  if(!file)return;
  const turn=++generation.current;setVerified(null);setError('');setBusy(true);
  try{
   const hash=await pdfHash(file);
   if(turn!==generation.current)return;
   const pages=matchingPages(sources,hash);
   if(!pages.length){setError('검색된 출처의 원본과 파일이 일치하지 않아요. 정확한 PDF를 선택해 주세요.');return;}
   setVerified({url:URL.createObjectURL(file),pages});
  }catch{if(turn===generation.current)setError('PDF 확인에 실패했어요. 50MB 이하 원본 파일과 보안 연결을 확인해 주세요.');}
  finally{if(turn===generation.current)setBusy(false);}
 }
 return <section className="source-pdf-access" aria-label="원본 PDF 연결">
  <h4>원본 PDF 확인</h4><p className="field-hint">내 컴퓨터의 PDF를 선택하면 출처의 SHA-256과 대조해요. 파일은 서버로 전송하지 않아요.</p>
  <label className="pdf-local-label">원본 PDF 선택<input type="file" accept="application/pdf,.pdf" onChange={choose} disabled={busy}/></label>
  {busy&&<p role="status">원본 일치 여부를 확인하고 있어요…</p>}
  {error&&<p role="alert">{error}</p>}
  {verified&&<div><p role="status">원본 파일 일치 · {verified.pages.length}개 페이지</p><div className="source-page-links">{verified.pages.map(p=><a key={p.id} href={verified.url+'#page='+p.page} target="_blank" rel="noopener noreferrer">{p.page}페이지 열기</a>)}</div><p className="field-hint">브라우저 PDF 뷰어에서 열립니다. 페이지 위치와 좌표 하이라이트는 별도 검증 대상입니다.</p></div>}
 </section>
}
