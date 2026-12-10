import React,{useEffect,useRef,useState} from 'react';
import {sourceCandidates,matchingPages,pdfHash,validateReview} from './source-pdf.mjs';
export default function SourcePdfAccess({sources}){
 const [verified,setVerified]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const generation=useRef(0);
 const [review,setReview]=useState([]),[reviewError,setReviewError]=useState('');
 const reviewTurn=useRef(0);
 useEffect(()=>()=>{generation.current++},[]);
 useEffect(()=>()=>{if(verified?.url)URL.revokeObjectURL(verified.url)},[verified]);
 if(!sourceCandidates(sources).length)return null;
 async function choose(e){
  const file=e.target.files?.[0];e.target.value='';
  if(!file)return;
  const turn=++generation.current;reviewTurn.current++;setReview([]);setReviewError('');setVerified(null);setError('');setBusy(true);
  try{
   const hash=await pdfHash(file);
   if(turn!==generation.current)return;
   const pages=matchingPages(sources,hash);
   if(!pages.length){setError('검색된 출처의 원본과 파일이 일치하지 않아요. 정확한 PDF를 선택해 주세요.');return;}
   setVerified({url:URL.createObjectURL(file),pages,hash});
  }catch{if(turn===generation.current)setError('PDF 확인에 실패했어요. 50MB 이하 원본 파일과 보안 연결을 확인해 주세요.');}
  finally{if(turn===generation.current)setBusy(false);}
 }
 async function chooseReview(e){
  const file=e.target.files?.[0];e.target.value='';
  const turn=++reviewTurn.current;setReview([]);setReviewError('');
  if(!file||!verified)return;
  try{
   if(file.size>12*1024*1024)throw Error();
   const pages=validateReview(JSON.parse(await file.text()),verified.hash,sources);
   if(turn===reviewTurn.current)setReview(pages);
  }catch{if(turn===reviewTurn.current)setReviewError('원본 해시 또는 현재 검색 근거와 일치하는 검토 좌표를 확인하지 못했어요.')}
 }
 return <section className="source-pdf-access" aria-label="원본 PDF 연결">
  <h4>원본 PDF 확인</h4><p className="field-hint">내 컴퓨터의 PDF를 선택하면 출처의 SHA-256과 대조해요. 파일은 서버로 전송하지 않아요.</p>
  <label className="pdf-local-label">원본 PDF 선택<input type="file" accept="application/pdf,.pdf" onChange={choose} disabled={busy}/></label>
  {busy&&<p role="status">원본 일치 여부를 확인하고 있어요…</p>}
  {error&&<p role="alert">{error}</p>}
  {verified&&<div><p role="status">원본 파일 일치 · {verified.pages.length}개 페이지</p><div className="source-page-links">{verified.pages.map(p=><a key={p.id} href={verified.url+'#page='+p.page} target="_blank" rel="noopener noreferrer">{p.page}페이지 열기</a>)}</div><p className="field-hint">브라우저 PDF 뷰어에서 열립니다. 로컬 질의에서 생성한 검토 JSON이 있으면 현재 출처와 일치하는 원문 위치를 화면에서도 확인할 수 있어요.</p>
  <label className="pdf-local-label">로컬 검토 JSON 선택<input type="file" accept=".json,application/json" onChange={chooseReview}/></label>
  {reviewError&&<p role="alert">{reviewError}</p>}
  {review.map((p,i)=><section key={p.page+'-'+i} className="pdf-review-page"><h5>{p.page}페이지 원문 검토</h5><svg viewBox={'0 0 '+p.width+' '+p.height} role="img" aria-label={p.page+'페이지 근거 강조'}><image href={'data:image/png;base64,'+p.png_base64} width={p.width} height={p.height}/>{p.marks.map((m,j)=><rect key={j} x={m.rect[0]} y={m.rect[1]} width={m.rect[2]-m.rect[0]} height={m.rect[3]-m.rect[1]} fill="#facc15" fillOpacity=".32" stroke="#ca8a04" strokeWidth="2"/>)}</svg><p className="field-hint">사용자가 제공한 로컬 검토 이미지예요. 원본 파일 해시와 근거 문구를 대조했지만 이미지 자체의 진위는 별도 확인이 필요해요.</p></section>)}
  </div>}
 </section>
}
