import AnswerMarkdown from "./AnswerMarkdown.jsx";
import CrudPanel from './CrudPanel.jsx';
import SelectField from './SelectField.jsx';
import QualityPanel from './QualityPanel.jsx';
import {LivePerformance} from './PerformancePanel.jsx';
import SyntheticLibrary from './SyntheticLibrary.jsx';
import React, { useState, useEffect, useRef } from 'react';
import SourcePdfAccess from './SourcePdfAccess.jsx';
import {streamQuery} from './query-progress.mjs';
import DocumentVersions from './DocumentVersions.jsx';
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css';
import './workspace.css';
import { createRoot } from 'react-dom/client';


const modules = [
  {id:'query', number:'01', title:'RAG 질의', desc:'근거 기반 답변', icon:'search'},
  {id:'agent', number:'02', title:'Agent 실행', desc:'추론과 검증', icon:'agent'},
  {id:'documents', number:'03', title:'문서 등록', desc:'PDF 처리', icon:'file'},
  {id:'database', number:'04', title:'데이터 관리', desc:'Supabase CRUD', icon:'database'},
  {id:'quality', number:'05', title:'품질 평가', desc:'검색 전략 비교', icon:'search'},
];
const paths = {
 search:'M21 21l-5-5M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z',
 agent:'M12 3v6m0 6v6M3 12h6m6 0h6M9 9h6v6H9zM4 4l3 3m10 10 3 3M4 20l3-3M17 7l3-3',
 file:'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h8',
 database:'M20 5c0 2-3.6 4-8 4S4 7 4 5s3.6-3 8-3 8 1 8 3ZM4 5v7c0 2 3.6 4 8 4s8-2 8-4V5M4 12v7c0 2 3.6 3 8 3s8-1 8-3v-7',
 sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0Z',
 moon:'M20.8 14.1A9 9 0 0 1 9.9 3.2 9 9 0 1 0 20.8 14.1Z',
 chevron:'m9 18 6-6-6-6',
};
function Icon({name}) {return <svg aria-hidden="true" className="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>;}
function PaneHeading({title,children,result=false}) {
 const H=result?'h3':'h2';
 return <header className="pane-heading"><H>{title}</H>{children&&<p>{children}</p>}</header>;
}
function EmptyResult({title='아직 실행한 작업이 없어요',children,suggestions=[],onChoose,steps=[]}) {
 return <div className="empty-result"><div className="empty-copy"><strong>{title}</strong><p>{children}</p></div>{steps.length>0&&<div className="idle-guide"><h4>실행 과정 안내</h4><ol>{steps.map((step,i)=><li key={step}><span aria-hidden="true">{String(i+1).padStart(2,'0')}</span>{step}</li>)}</ol></div>}{suggestions.length>0&&<div className="suggestions" aria-label="추천 질문"><h4>추천 질문</h4>{suggestions.map(q=><button key={q} type="button" onClick={()=>onChoose(q)}><span>{q}</span><svg aria-hidden="true" className="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round"><path d="M19 19 5 5m0 0v10M5 5h10"/></svg></button>)}</div>}</div>;
}
function SafetyNotice(){return <div className="safety-note"><span aria-hidden="true">!</span><p>AI 응답은 참고용입니다. 현장 적용 전 관련 기준과 전문가 검토가 필요합니다.</p></div>;}
function useResultReveal(id,busy,hasResult){
 const wasBusy=React.useRef(false);
 useEffect(()=>{
  const finished=wasBusy.current&&!busy&&hasResult;
  wasBusy.current=busy;
  if(!finished||!window.matchMedia('(max-width:900px)').matches)return;
  const panel=document.getElementById(id);
  if(!panel||panel.closest('[hidden]'))return;
  const result=panel.querySelector('.result-pane');
  if(result){result.scrollIntoView({block:'start',behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});}
 },[id,busy,hasResult]);
}
function ModeControl({live,setLive,busy,offline=false,agent=false}) {
 return <div className="mode-field"><span className="field-label">실행 모드 <small>{live?'LIVE':offline?'OFFLINE':'MOCK'}</small></span><label className="mode-control"><input type="checkbox" checked={live} disabled={busy} onChange={e=>setLive(e.target.checked)}/><span>실제 모델 사용 (LIVE)</span></label><p className="field-hint">{live?'LIVE는 승인된 환경에서만 실행할 수 있어요.':offline?'합성 문서만 검색하며 외부 모델을 호출하지 않아요.':agent?'MOCK Agent는 합성 문서를 검색하며 외부 모델을 호출하지 않아요.':'MOCK은 연결만 확인하며 실제 검색을 하지 않아요.'}</p></div>;
}
function RawResult({body,status,kind,traceId,id,children}){
 return <details className="technical-summary"><summary>실행 상세 · 원본 API 응답</summary><div className="detail-inner">{children}{(status!=null||kind||traceId)&&<Metrics items={ [['HTTP 상태',status],['응답 유형',kind],['추적 ID (trace_id)',traceId]] }/>}{body!=null&&<pre id={id} tabIndex={0} role="region" aria-label="원본 API 응답 JSON">{JSON.stringify(body,null,2)}</pre>}{body==null&&<p className="field-hint">표시할 JSON 응답이 없어요.</p>}</div></details>;
}
function Metrics({items}) {
 const valid=items.filter(([,v])=>v!==undefined&&v!==null&&v!=='');
 return valid.length>0?<dl className="metrics" data-count={valid.length}>{valid.map(([k,v])=><div key={k}><dt>{k}</dt><dd>{String(v)}</dd></div>)}</dl>:null;
}
function budgetHeld(result){return result?.body?.usage?.answer_policy?.chat_budget?.status==="ESTIMATE_EXCEEDS";}
function mockConnection(result){
 const b=result?.body;
 return result?.ok&&result.kind==='json'&&b?.mode==='MOCK'&&Array.isArray(b.sources)&&b.sources.length===0&&b.usage?.embedding_calls===0&&b.usage?.llm_calls===0;
}
function queryHeld(result){return result?.ok&&(result.body?.answer_status==="ABSTAIN"||result.body?.decision==="ABSTAIN"||(Array.isArray(result.body?.sources)&&result.body.sources.length===0));}
function queryIncomplete(result){return result?.ok&&result.body?.mode==="LIVE"&&(result.body?.usage?.truncated===true||result.body?.usage?.empty_answer===true||typeof result.body?.answer!=="string"||!result.body.answer.trim());}
function QueryProgress({stage}){
 const [elapsed,setElapsed]=useState(0);
 useEffect(()=>{
  const start=performance.now();
  const timer=setInterval(()=>setElapsed(Math.floor((performance.now()-start)/1000)),1000);
  return ()=>clearInterval(timer);
 },[]);
 const steps=[['accepted','접수'],['routed','분류'],['retrieved','근거 검색'],['answer_ready','답변 준비'],['answer_validated','근거 검증']];
 const index=steps.findIndex(([id])=>id===stage);
 return <div className="query-progress">{index>=0&&<ol className="execution-steps" aria-label="실행 진행 단계">{steps.map(([id,label],i)=><li key={id} data-state={i<index?'done':i===index?'current':'next'} aria-current={i===index?'step':undefined}>{label}</li>)}</ol>}<p className="working" role="status">{{accepted:'요청을 접수했어요.',routed:'질문 유형을 확인했어요.',retrieved:'검색을 완료했어요. 답변을 준비하고 있어요.',answer_ready:'답변 준비가 완료됐어요.',answer_validated:'설정된 근거 검사를 통과했어요.'}[stage]||'질문을 처리하고 있습니다…'}</p><p className="field-hint">경과 시간 <span aria-live="off">{elapsed}초</span>{elapsed>=10?' · 외부 연결이나 답변 생성에 시간이 걸릴 수 있어요.':''}</p></div>;
}
function queryPartial(result){return result?.ok&&result.body?.answer_status==="PARTIAL";}
function agentTone(r){return r.status==="ABSTAINED"||r.decision==="ABSTAIN"?"warning":["CANCELLED","CANCELED","RUNNING","PENDING"].includes(r.status)?"neutral":r.status==="DONE"?(r.decision==="ANSWER"?"success":"warning"):"error";}
function agentStatus(s){return ({DONE:"실행 완료",ABSTAINED:"답변 보류",RUNNING:"실행 중",PENDING:"대기 중",CANCELLED:"취소됨",CANCELED:"취소됨",FAILED:"실행 실패",ERROR:"실행 오류"})[s]||s;}
function Evidence({sources,usage,anchorPrefix,label="참고 근거",citedIds}) {
 const render=(s,i)=><li key={i} id={anchorPrefix?`${anchorPrefix}-source-${i+1}`:undefined} tabIndex={anchorPrefix?-1:undefined}><span className="source-number">{String(i+1).padStart(2,'0')}</span><div><strong>{s.source||s.document_id||s.id||'출처 미표시'}</strong><p>{[s.page!=null?'페이지 '+s.page:null,s.material,s.version!=null?'버전 '+s.version:null,Array.isArray(citedIds)?(citedIds.includes(s.id)?'답변에 인용됨':'검색 후보'):null].filter(Boolean).join(' · ')}</p>{typeof s.source_excerpt==='string'&&s.source_excerpt&&<details className="source-preview"><summary>검색 근거 내용 보기</summary><div className="source-preview-body">{s.source_excerpt}</div>{s.source_excerpt_truncated&&<p className="source-preview-note">검색된 텍스트의 일부만 표시합니다.</p>}</details>}</div></li>;
 const first=6;
 return <div className="evidence">{Array.isArray(sources)&&<section className="evidence-section"><h4>{label} <span>{sources.length}개{Array.isArray(citedIds)?' · 인용 '+sources.filter(s=>citedIds.includes(s.id)).length+'개':''}</span></h4>{sources.length===0?<p className="field-hint">조회된 근거가 없습니다.</p>:<><ol className="source-list">{sources.slice(0,first).map(render)}</ol>{sources.length>first&&<details className="more-sources" key={sources.map(s=>String(s.id)).join('|')}><summary>나머지 근거 {sources.length-first}개 보기</summary><ol className="source-list" start={first+1}>{sources.slice(first).map((s,i)=>render(s,i+first))}</ol></details>}</>}</section>}{usage&&<Metrics items={ [['임베딩 호출',usage.embedding_calls],['모델 호출',usage.llm_calls]] }/>}</div>;
}
function ResponseError({result}) {
 if(result.ok)return null;
 const detail=result.body?.detail;
 const message=detail==='서버 처리 시간이 한도를 넘었어요. 자동 재요청하지 않았어요.'?detail:result.kind==='protocol'?'서버 응답 형식 또는 검증 상태가 올바르지 않아요. 결과를 표시하지 않았어요.':result.kind==='network'?'서버 연결을 확인한 뒤 다시 시도하세요.':result.status===401||result.status===403?'인증 토큰과 기능 활성화 설정을 확인하세요.':result.status===503?'서버 또는 연결 설정을 확인하세요.':typeof detail==='string'?detail:'원본 응답에서 오류 정보를 확인하세요.';
 return <p className="error-explanation">{message}</p>;
}

const workflowSteps={
 query:['질문과 실행 모드 선택','답변 및 인용 근거 확인','필요시 원문 재검토'],
 agent:['복합 질문과 실행 조건 입력','검색·검증 진행 확인','결과와 미확인 항목 점검'],
 documents:['PDF와 자료 범위 확인','파싱 및 등록 결과 확인','문서 버전과 활성 상태 확인'],
 database:['인증 및 대상 레코드 확인','등록·수정·삭제 선택','반영 결과 재조회'],
 quality:['평가 종류와 기준 선택','전략별 성능 비교','실패 사례와 개선 후보 검토']
};
function WorkflowGuide({active}) {
 return <details className="workflow-guide" key={active}><summary>작업 순서 확인</summary><ol>{workflowSteps[active].map((step,i)=><li key={step}><span aria-hidden="true">{i+1}</span>{step}</li>)}</ol></details>;
}
function Workspace({children}) {
 const [theme,setTheme]=useState(()=>{try{return localStorage.getItem('safety-lab-theme')==='dark'?'dark':'light';}catch{return 'light';}});
 const readPage=()=>{const key=window.location.hash.slice(1);return modules.some(m=>m.id===key)?key:'query';};
 const [active,setActive]=useState(readPage);
 useEffect(()=>{document.documentElement.dataset.theme=theme;document.querySelector('meta[name="theme-color"]')?.setAttribute('content',theme==='dark'?'#171a1f':'#f7f8fa');try{localStorage.setItem('safety-lab-theme',theme);}catch{}},[theme]);
 useEffect(()=>{const update=()=>setActive(readPage());window.addEventListener('hashchange',update);window.addEventListener('popstate',update);return ()=>{window.removeEventListener('hashchange',update);window.removeEventListener('popstate',update);};},[]);
 useEffect(()=>{window.scrollTo({top:0,behavior:"instant"});},[active]);
 const current=modules.find(m=>m.id===active);
 const pages=React.Children.toArray(children);
 function navigate(event,id) {
  if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
  event.preventDefault();
  if(window.location.hash!=='#'+id)window.history.pushState(null,'','#'+id);
  setActive(id);
 }
 return <div className="workspace">
  <a className="skip" href="#main-content" onClick={e=>{e.preventDefault();document.getElementById("main-content")?.focus();}}>본문으로 이동</a>
  <header className="site-header">
   <div className="header-inner">
    <a className="brand" href="#query" onClick={e=>navigate(e,'query')}><img src="/favicon.svg" alt="" width="32" height="32"/><strong>산업안전 AI</strong></a>
    <nav className="top-nav" aria-label="주요 기능">{modules.map(m=><a key={m.id} className={'nav-link '+(active===m.id?'is-active':'')} aria-current={active===m.id?'page':undefined} href={'#'+m.id} onClick={e=>navigate(e,m.id)}>{m.title}</a>)}</nav>
    <button className="theme-button" type="button" onClick={()=>setTheme(t=>t==='dark'?'light':'dark')} aria-label={theme==='dark'?'라이트 모드로 변경':'다크 모드로 변경'} title={theme==='dark'?'라이트 모드':'다크 모드'}><Icon name={theme==='dark'?'sun':'moon'}/></button>
   </div>
  </header>
  <main id="main-content" className="content" data-page={active} tabIndex={-1}>
   <header className="intro">
    <h1>{current.title}</h1>
    <p>{({query:'산업안전 질문을 입력하고 검색된 근거와 답변을 확인하세요.',agent:'복합 질문을 실행하고 추론 과정과 근거 검증 결과를 확인하세요.',documents:'PDF를 등록하고 문서 처리 결과를 확인하세요.',database:'데이터베이스 레코드를 등록하고 관리하세요.',quality:'동일한 질문으로 검색 전략을 비교하고 실패한 문항을 확인하세요.'})[active]}</p>
    
   </header>
   <WorkflowGuide active={active}/>
   <div className="pages">{pages.map((page,i)=><div className="task-page" key={modules[i].id} hidden={active!==modules[i].id}>{page}</div>)}</div>
   <footer className="footer"><span>산업안전 AI</span></footer>
  </main>
 </div>;
}

// Turns a fetch outcome into one of: network failure, HTTP response with JSON body, HTTP response without JSON body.
async function callQuery(question, live, token, quality=null, signal, previous=null) {
  let response;
  try {
    response = await fetch(quality?'/api/quality/query':'/api/query', {
      signal, method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(live ? { Authorization: 'Bearer ' + token } : {}) },
      body: JSON.stringify(quality?{question,strategy:quality.strategy,...(quality.documentId?{document_ids:[quality.documentId]}:{})}:{ question, live,...(previous?{previous_question:previous}:{}) }),
    });
  } catch {
    return { kind: 'network', status: null, body: null };
  }
  let text;
  try { text = await response.text(); }
  catch { return {kind:'network',status:response.status,ok:false,body:null}; }
  let body = null;
  try {
    body = JSON.parse(text);
  } catch {
    body = null;
  }
  return {
    kind: body !== null && typeof body === 'object' ? 'json' : 'non-json',
    status: response.status,
    ok: response.ok,
    traceId: response.headers.get('X-Trace-Id'),
    body,
  };
}

function statusLine(result) {
  if (result.kind === 'network') return '네트워크 오류 — 서버에 연결하지 못했습니다 (HTTP 응답 없음)';
  const label = result.ok ? '성공' : '오류';
  const suffix = result.kind === 'non-json' ? ' · JSON이 아닌 응답 (프록시/플랫폼 오류 가능)' : '';
  return `HTTP ${result.status} · ${label}${suffix}`;
}

async function asJson(response) {
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  return { kind: body !== null ? 'json' : 'non-json', status: response.status, ok: response.ok, body };
}

// Gate C: one PDF per request. Mock mode sends the PDF in the request body; supabase mode (C-3) asks the API for a
// one-time upload ticket, uploads the PDF straight to the private Storage bucket through the signed URL (the PDF never
// passes through the API function), then asks the API to verify and process it. The ticket secret and signed URL stay
// in this function's memory only and are never displayed.
async function registerPdf(file, token) {
  const auth = { Authorization: 'Bearer ' + token };
  try {
    const policy = await asJson(await fetch('/api/documents/policy'));
    if(!policy.ok||policy.kind!=='json')return {...policy,ok:false};
    if(policy.body?.mode==='off')return {kind:'json',status:403,ok:false,body:{status:'REGISTRATION_DISABLED',detail:'현재 환경에서는 문서 등록을 사용할 수 없어요.'}};
    if(!['mock','supabase'].includes(policy.body?.mode)||!['request-body','signed-url'].includes(policy.body?.upload)||(policy.body.mode==='supabase')!==(policy.body.upload==='signed-url'))return {kind:'json',status:503,ok:false,body:{detail:'문서 등록 설정을 확인할 수 없어요.'}};
    if (policy.body?.upload !== 'signed-url') {
      return await asJson(await fetch('/api/documents', {
        method: 'POST',
        headers: { 'Content-Type': 'application/pdf', 'X-Filename': encodeURIComponent(file.name), ...auth },
        body: file,
      }));
    }
    const ticket = await asJson(await fetch('/api/documents/uploads', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...auth },
      body: JSON.stringify({ filename: file.name, size: file.size }),
    }));
    if (ticket.status !== 201) return ticket;
    const put = await fetch(ticket.body.upload_url, { method: 'PUT', headers: { 'Content-Type': 'application/pdf' }, body: file });
    if (!put.ok) return { kind: 'storage', status: put.status, ok: false, body: { status: 'UPLOAD_FAILED', reason: 'STORAGE_HTTP_' + put.status } };
    return await asJson(await fetch(`/api/documents/uploads/${encodeURIComponent(ticket.body.upload_id)}/complete`, {
      method: 'POST',
      headers: { 'X-Upload-Secret': ticket.body.upload_secret, ...auth },
    }));
  } catch {
    return { kind: 'network', status: null, body: null };
  }
}

function DocumentRegistration() {
  const [file, setFile] = useState(null);
  const [fileError,setFileError]=useState('');
  function chooseFile(e){const next=e.target.files?.[0]??null;setResult(null);setFileError('');if(next&&(!/\.pdf$/i.test(next.name)||next.size===0)){setFile(null);e.target.value='';setFileError('내용이 있는 PDF 파일을 선택하세요.');return}setFile(next);}
  function clearFile(){setFile(null);setResult(null);setFileError('');const el=document.getElementById('document-file');if(el){el.value='';el.focus();}}
  const [token, setToken] = useState('');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    if (!file || !token.trim() || busy) return;
    setBusy(true);setResult(null);
    try {
      setResult(await registerPdf(file, token));
    } finally {
      setBusy(false);
    }
  }

  const docStatus = result?.body?.status;
  useResultReveal("documents",busy,!!result);
  return (
    <section id="documents" className="lab-panel">
      <div className="panel-body split-workspace">
      <form className="task-form" onSubmit={submit} aria-busy={busy}>
        <PaneHeading title="등록할 문서"/>
        <span id="document-file-label" className="field-label">PDF 파일 <small>1개 선택</small></span>
        <div className="file-field">
          <input id="document-file" aria-labelledby="document-file-label" className="visually-hidden" type="file" accept="application/pdf,.pdf" disabled={busy} onChange={chooseFile}/>
          <label className="upload-target" htmlFor="document-file"><Icon name="file"/><span><strong>{file?file.name:'PDF 파일 선택'}</strong><small>{file?Math.max(1,Math.round(file.size/1024))+' KB · 클릭하여 변경':'한 번에 PDF 파일 1개를 등록할 수 있습니다.'}</small></span><span className="upload-action">{file?'변경':'파일 선택'}</span></label>{file&&<button className="file-clear" type="button" disabled={busy} onClick={clearFile}>선택 해제</button>}{fileError&&<p role="alert">{fileError}</p>}
        </div>
        <label className="field-label" htmlFor="document-token">서비스 인증 토큰</label>
        <input id="document-token" type="password" autoComplete="off" placeholder="인증 토큰을 입력하세요." disabled={busy} value={token} onChange={(e) => {setToken(e.target.value);setResult(null);}} />
        <div className="actions"><button className="primary" disabled={busy || !file || !token.trim()}>{busy ? '처리 중…' : '문서 등록'}</button></div>
      </form>
      <div className="result-pane" data-empty={!result&&!busy} aria-busy={busy}><PaneHeading title="처리 결과" result/>
      {busy && <p className="working" role="status">PDF를 처리하고 있습니다…</p>}
      {result && (
        <div className="result-content">
          <div className="document-identity"><Icon name="file"/><div><strong>{file?.name}</strong><p>PDF · {file?Math.max(1,Math.round(file.size/1024))+" KB":""}</p></div></div>
          <p id="doc-status" role="status" data-doc-status={docStatus ?? ''} data-http-status={result.status ?? ''}
             data-tone={docStatus==='LOCAL_REQUIRED'?'warning':docStatus==='DUPLICATE'?'neutral':result.ok&&docStatus==='DONE'?'success':'error'}>
            {result.kind === 'network' ? '네트워크 오류' : (({DONE:'등록 완료',LOCAL_REQUIRED:'로컬 처리 필요',DUPLICATE:'중복 문서',REGISTRATION_DISABLED:'문서 등록 비활성'})[docStatus]??docStatus??'등록 실패')}{docStatus&&<span className="http-label">{docStatus}</span>}
          </p>
          {!['LOCAL_REQUIRED','DUPLICATE'].includes(docStatus)&&<ResponseError result={result}/>}
          {docStatus==='LOCAL_REQUIRED'&&<div className="quality-next"><strong>다음 작업</strong><p>온라인 등록 한도 또는 OCR 필요 여부를 확인하고, 원본 파일을 보존한 채 승인된 로컬 처리 경로를 사용하세요.</p></div>}
          {docStatus==='DUPLICATE'&&<p className="field-hint">이미 등록된 동일 문서입니다.</p>}
          {result.body&&<Metrics items={ [['처리 페이지',result.body.gate?.page_count],['청크 수',result.body.chunks],['문서 버전',result.body.version??result.body.existing?.version],['저장 횟수',result.body.store_writes]] }/>}
          {typeof result.body?.message==='string'&&<p className="field-hint">{result.body.message}</p>}
          {['DONE','DUPLICATE','LOCAL_REQUIRED'].includes(docStatus)&&<DocumentVersions key={result.body?.document_id||result.body?.existing?.doc_id||'unknown'} documentId={result.body?.document_id||result.body?.existing?.doc_id} token={token}/>}
          <RawResult body={result.body} status={result.status} kind={result.kind} id="doc-body"><Metrics items={ [['문서 ID',result.body?.document_id],['처리 모드',result.body?.mode],['파서 (Parser)',result.body?.gate?.parser],['처리 사유 (reason)',result.body?.reason]] }/></RawResult>
        </div>
      )}
      {!result && !busy && <EmptyResult title="PDF 등록 후 확인할 수 있어요">처리 상태, 페이지와 청크 수가 표시돼요. 온라인 처리 한도를 넘거나 OCR이 필요하면 LOCAL_REQUIRED 상태로 안내해요.</EmptyResult>}
      </div></div>
      <SyntheticLibrary/>
    </section>
  );
}

// ---- Gate D: integrated agent (separate endpoints /api/agent/*; /api/query above is unchanged) ----
async function agentHeaders(live, token, user) {
  if (!live) return { 'X-Agent-User': user || 'instructor' };
  const s = await asJson(await fetch('/api/agent/session', {
    method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ user: user || 'instructor' }),
  }));
  if (!s.ok) throw new Error(`session HTTP ${s.status}`);
  return { 'X-Agent-Session': s.body.session, Authorization: `Bearer ${token}` };
}

async function streamAgent(question, live, headers, onEvent) {
  const r = await fetch('/api/agent/runs/stream', {
    method: 'POST', headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify({ question, live }),
  });
  if (!r.ok || !r.body) return { status: r.status, body: await r.text() };
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = '', receivedResult=false;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const block = buf.slice(0, i);
      buf = buf.slice(i + 2);
      const kind = /^event: (.*)$/m.exec(block)?.[1];
      const data = /^data: (.*)$/m.exec(block)?.[1];
      if (kind && data) {if(kind==='result')receivedResult=true;onEvent(kind, JSON.parse(data));}
    }
  }
  return { status: r.status, receivedResult };
}

function AgentPanel() {
  const [question, setQuestion] = useState('');
  const [live, setLive] = useState(false);
  const [token, setToken] = useState('');
  const [user, setUser] = useState('instructor');
  const [nodes, setNodes] = useState([]);
  const [threadId, setThreadId] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [hdrs, setHdrs] = useState(null);
  const [runLive,setRunLive]=useState(false);
  const [actionResult,setActionResult]=useState(null);
  const [actionBusy,setActionBusy]=useState(false);

  async function run(e) {
    e.preventDefault();
    setBusy(true); setNodes([]); setResult(null); setError(''); setThreadId(''); setActionResult(null);setRunLive(live);
    try {
      const h = await agentHeaders(live, token, user);
      setHdrs(h);
      const r = await streamAgent(question, live, h, (kind, data) => {
        if (kind === 'start') setThreadId(data.thread_id);
        else if (kind === 'node') setNodes((n) => [...n, data]);
        else if (kind === 'result') setResult(data);
        else setError(`${kind}: ${JSON.stringify(data)}`);
      });
      if (r.status !== 200) setError(`HTTP ${r.status}`);
      else if(!r.receivedResult)setError('실행 결과를 수신하지 못했어요. 실행 상태를 확인하거나 다시 시도하세요.');
    } catch (err) {
      setError(String(err.message || err));
    } finally {
      setBusy(false);
    }
  }

  async function action(kind) {
    if (!threadId || !hdrs || actionBusy) return;
    setActionBusy(true);setActionResult(null);
    try {
      const q = runLive ? '?live=true' : '';
      const r = await asJson(await fetch(`/api/agent/runs/${encodeURIComponent(threadId)}${kind === 'status' ? '' : `/${kind}`}${q}`,
        { method: kind === 'status' ? 'GET' : 'POST', headers: hdrs }));
      setActionResult({...r,kind});
      if (r.ok && kind==='resume') setResult(r.body);
    } catch {
      setActionResult({kind,ok:false,status:null,body:null});
    } finally {setActionBusy(false);}
  }

  useResultReveal('agent',busy,!!result||!!error);
  const synthetic = (result?.materials ?? []).some((m) => m.material === 'synthetic');
  const unclassified = (result?.materials ?? []).some((m) => m.material === 'unclassified');
  return (
    <section id="agent" className="lab-panel">
      <div className="panel-body">
      <form className="task-form" onSubmit={run} aria-busy={busy}>
        <PaneHeading title="복합 질문 작성"/>
        <label className="field-label" htmlFor="agent-question">복합 질문 <small>{question.length} / 1000</small></label>
        <textarea id="agent-question" rows={4} placeholder="여러 조건을 포함한 질문을 입력하세요." required maxLength={1000} disabled={busy} value={question} onChange={(e) => setQuestion(e.target.value)} />
        <div className="settings-row" role="group" aria-label="Agent 실행 설정">
          <ModeControl live={live} setLive={setLive} busy={busy} agent/>
          <div className="user-field"><label className="field-label" htmlFor="agent-user">사용자 ID</label><input id="agent-user" placeholder="사용자 ID" value={user} disabled={busy} onChange={e=>setUser(e.target.value)}/><p className="field-hint">실행 기록을 구분하는 식별자</p></div>
        </div>
        {live && <div className="field-group"><label className="field-label" htmlFor="agent-token">서비스 인증 토큰</label><input id="agent-token" type="password" autoComplete="off" placeholder="인증 토큰을 입력하세요." disabled={busy} value={token} onChange={(e) => setToken(e.target.value)} /></div>}
        <div className="actions"><button id="agent-run" className="primary" disabled={busy||!question.trim()||(live&&!token.trim())}>{busy ? '실행 중…' : 'Agent 실행'}</button></div>
        {threadId&&<div className="agent-actions" aria-label="Agent 실행 제어"><button type="button" disabled={!threadId||actionBusy} onClick={() => action('status')}>상태</button>
        <button type="button" disabled={!threadId || !busy || actionBusy} onClick={() => action('cancel')}>취소</button>
        <button type="button" disabled={!threadId || busy || actionBusy} onClick={() => action('resume')}>재개</button></div>}
        <SafetyNotice/>
      </form>
      <div className="result-pane" data-empty={!busy&&!result&&!error&&!threadId} aria-busy={busy}><PaneHeading title="실행 및 검증 결과" result/>
      {busy && <p className="working" role="status">Agent를 실행하고 있습니다…</p>}
      {!result && !busy && !error && !threadId && <EmptyResult title="복합 질문을 입력해 보세요" steps={["질문 분해","근거 검색","답변 검증"]} suggestions={['고소 작업과 밀폐 공간 작업의 위험요인을 비교해 줘.','작업 전 점검 사항과 필요한 보호구를 함께 알려 줘.']} onChoose={q=>{setQuestion(q);document.getElementById('agent-question')?.focus();}}>LangGraph Agent의 실행 과정과 최종 판정을 확인할 수 있어요.</EmptyResult>}
      {result && (
        <div className="result-content">
          <p id="agent-status" role="status" data-status={result.status} data-decision={result.decision ?? ''}
             data-tone={agentTone(result)}>
            {agentStatus(result.status)}{result.decision==='ABSTAIN'&&result.reason==='NO_EVIDENCE'?' · 확인된 근거 없음':''}<span className="http-label">{result.status}{result.decision?' · '+result.decision:''}</span>
          </p>
          {synthetic && (
            <p id="agent-material-notice" role="note" className="material-notice">
              합성 교육 자료를 근거로 한 답변입니다. 실제 법령이나 산업안전 기준이 아닙니다.
            </p>
          )}
          {unclassified && (
            <p role="note" className="material-notice">분류되지 않은 자료가 포함되어 있습니다. 실제 기준으로 간주하지 마십시오.</p>
          )}
          {result.decision==='ABSTAIN'&&<p className="plain-explanation">{result.reason==='NO_EVIDENCE'?'확인된 근거가 충분하지 않아요. 질문을 구체화하거나 관련 문서를 등록해 보세요.':'답변이 보류됐어요. 실행 상세에서 원본 사유를 확인해 보세요.'}</p>}
          {result.answer && <div className="answer-block"><h4>답변</h4><AnswerMarkdown id="agent-answer" answer={result.answer} sources={result.sources} anchorPrefix="agent"/></div>}
          <Evidence sources={result.sources} anchorPrefix="agent"/>
          
          {(result.unanswered ?? []).length > 0 && <section className="agent-next"><h4>확인하지 못한 질문</h4><ul>{result.unanswered.map((q,i)=><li key={i}>{q}</li>)}</ul><p className="field-hint">해당 부분의 자료를 보완한 뒤 다시 실행해 주세요.</p></section>}
          {Array.isArray(result.subagents)&&result.subagents.length>0&&<section className="agent-next" aria-label="하위 검색 결과"><h4>하위 검색 결과</h4><ol>{result.subagents.map((a,i)=><li key={a.agent_id||i}><strong>{a.query||a.task_id||'하위 검색 '+(i+1)}</strong> · {({OK:'검색 완료',EMPTY:'근거 미확보',FAILED:'검색 실패'})[a.status]||a.status||'상태 미확인'}</li>)}</ol></section>}
          <RawResult body={result} id="agent-body"><Metrics items={ [['실행 상태 (status)',result.status],['판정 (decision)',result.decision],['판정 사유 (reason)',result.reason],['질문 유형 (qtype)',result.qtype],['서브에이전트',Array.isArray(result.subagents)?result.subagents.length:undefined],['임베딩 호출',result.usage?.embedding_calls],['LLM 호출',result.usage?.llm_calls]] }/></RawResult>
        </div>
      )}
      {(threadId||nodes.length>0||error||actionResult)&&<div className="agent-history"><h4>실행 과정</h4>{threadId && <p className="thread-id">thread_id={threadId}</p>}
      {nodes.length > 0 && (
        <ol id="agent-nodes">
          {nodes.map((n, i) => <li key={i}><span>{({guard:'입력 확인',planner:'질문 계획',plan:'질문 계획',classify:'질문 분류',retrieval_agent:'하위 근거 검색',retrieve:'근거 검색',rerank:'근거 재정렬',evidence:'근거 선정',context:'문맥 구성',answer:'답변 생성',synthesize:'답변 구성',verify:'답변 검증',finalize:'결과 정리',withhold:'답변 보류'})[n.node]||n.node}</span>{n.status&&<small>{agentStatus(n.status)}</small>}</li>)}
        </ol>
      )}
      {error && <p role="alert" className="error-explanation">{error}</p>}
      {actionResult&&<div className="action-result"><p role="status" data-tone={actionResult.ok?'success':'error'}>{({status:'상태 확인',cancel:'취소 요청',resume:'재개'})[actionResult.kind]} · {actionResult.ok?'요청 성공':'요청 실패'} · HTTP {actionResult.status??'응답 없음'}</p><Metrics items={ [['실행 상태 (status)',actionResult.body?.status],['취소 상태',actionResult.body?.cancel]] }/><details><summary>요청 응답 상세</summary><pre tabIndex={0} role="region" aria-label="Agent 요청 응답 JSON">{JSON.stringify(actionResult.body,null,2)}</pre></details></div>}
</div>}
      </div></div>
    </section>
  );
}

function HighlightedSource({text,excerpt}) {
 const at=typeof text==='string'&&excerpt?text.indexOf(excerpt):-1;
 if(at<0)return null;
 return <details className="source-preview"><summary>원문 문맥 확인</summary><div className="source-preview-body">{text.slice(0,at)}<mark>{excerpt}</mark>{text.slice(at+excerpt.length)}</div></details>
}
function QualityResult({body}) {
 const tasks=Array.isArray(body.tasks)?body.tasks:[], sources=Array.isArray(body.sources)?body.sources:[];
 const verification=body.verification||{}, stages=Array.isArray(body.stages)?body.stages:[];
 const names={plan:'질문 분석',retrieve:'문서 검색',extract:'원문 발췌',verify:'원문 대조'};
 return <>
   <p role="note">합성 자료에서 찾은 원문입니다. 실제 법령이나 안전 기준이 아니며 의미 검증을 수행하지 않습니다.</p>
   <section className="quality-results" aria-label="질문별 근거">
     <h4>질문별 근거 <span className="field-hint">{tasks.filter(t=>t.status==='SUPPORTED_EXCERPT').length}/{tasks.length}개 확보</span></h4>
     <ol className="quality-task-list">{tasks.map((t,i)=>{
       const source=sources.find(s=>s.id===t.source_id);
       return <li key={i}><div className="quality-task-header"><span className="source-number">{String(i+1).padStart(2,'0')}</span><strong>{t.query}</strong><span className="quality-tag" data-match={t.status==='SUPPORTED_EXCERPT'}>{t.status==='SUPPORTED_EXCERPT'?'원문 일치':'근거 미확보'}</span></div>
        {!t.excerpt&&t.review_candidate?.status==='REVIEW_ONLY'&&typeof t.review_candidate.excerpt==='string'&&<details className="review-candidate"><summary>검토용 원문 후보 보기 · 답변 아님</summary><div className="detail-inner"><p className="field-hint">질문과 일부 일치하지만 의미 검증을 통과한 답변은 아니에요.</p><blockquote>{t.review_candidate.excerpt}</blockquote><p className="quality-source">{t.review_candidate.source||'출처 미확인'} · {t.review_candidate.page??'—'}페이지</p></div></details>}
        {t.excerpt?<><blockquote>{t.excerpt}</blockquote>{source&&<><p className="quality-source">{source.source} · {source.page}페이지{source.version!=null?' · 버전 '+source.version:''}</p><HighlightedSource text={source.text} excerpt={t.excerpt}/></>}</>:<p className="field-hint">선택한 문서에서 해당 질문에 일치하는 원문을 찾지 못했어요.</p>}
       </li>
     })}</ol>
   </section>
   {Array.isArray(body.diagnostics)&&body.diagnostics.length>0&&<details className="retrieval-diagnostics"><summary>검색 후보 및 선택 과정</summary><div className="detail-inner">{body.diagnostics.map((d,i)=><section key={i}><h4>{d.query}</h4><ol className="quality-rank-list">{d.ranked.map((r,j)=><li key={r.id}><span className="source-number">{j+1}</span><div><strong>{r.source||r.id}</strong><p className="field-hint">{r.page}페이지 · 유사도 {Number.isFinite(r.similarity)?r.similarity.toFixed(3):'—'} · 점수 {Number.isFinite(r.score)?r.score.toFixed(3):'—'}</p></div><span className="quality-tag" data-match={r.selected}>{r.selected?'선택':'제외'}</span></li>)}</ol></section>)}<p className="field-hint">검색 점수는 정답 확률이 아니며, 선택된 근거가 실제 답변을 보장하지 않습니다.</p></div></details>}
   <section className="quality-progress" aria-label="실행 과정"><h4>실행 과정</h4><ol>{stages.map((s,i)=><li key={i}><span>{names[s.stage]||s.stage}</span><small>{s.ms}ms</small></li>)}</ol><p className="field-hint">원문 대조: {verification.passed===true?'일치':verification.passed===false?'불일치로 보류':'검사할 발췌 없음'} · 의미 검증: 미실행</p></section>
 </>;
}

function App() {
  const [question, setQuestion] = useState('');
  const [live, setLive] = useState(false);
  const [token, setToken] = useState('');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [cancelled,setCancelled]=useState(false);
  const [progressEnabled,setProgressEnabled]=useState(false);
  const [previousQuestion,setPreviousQuestion]=useState('');
  const [usePrevious,setUsePrevious]=useState(false);
  const [stage,setStage]=useState(null);
  const queryRequest=useRef(null);
  useEffect(()=>()=>queryRequest.current?.abort(),[]);

  const [offline,setOffline]=useState(false);
  const [strategy,setStrategy]=useState('hybrid');
  const [documentId,setDocumentId]=useState('');
  const [catalog,setCatalog]=useState([]);
  const [catalogStatus,setCatalogStatus]=useState('idle');
  const [catalogAttempt,setCatalogAttempt]=useState(0);
  useEffect(()=>{
    if(!offline||live)return;
    const controller=new AbortController();
    setCatalogStatus('loading');setCatalog([]);
    fetch('/api/quality/documents',{signal:controller.signal}).then(r=>{
      if(!r.ok)throw Error('catalog');
      return r.json();
    }).then(r=>{if(!controller.signal.aborted){if(!Array.isArray(r.documents))throw Error('catalog');setCatalog(r.documents);setCatalogStatus('ready');}})
    .catch(()=>{if(!controller.signal.aborted)setCatalogStatus('error');});
    return ()=>controller.abort();
  },[offline,live,catalogAttempt]);
  function changeLive(v){setLive(v);setOffline(false);setDocumentId('');setResult(null);setPreviousQuestion('');setUsePrevious(false);}
  function changeOffline(v){setOffline(v);setDocumentId('');setResult(null);setPreviousQuestion('');setUsePrevious(false);}
  useResultReveal('query',busy,!!result);
  async function ask(e) {
    e.preventDefault();
    queryRequest.current?.abort();
    const controller=new AbortController();queryRequest.current=controller;
    setBusy(true);setResult(null);setCancelled(false);setStage(null);
    try {
      const previous=live&&usePrevious&&previousQuestion?previousQuestion:null;
      const next=progressEnabled&&!offline?await streamQuery(question,live,token,controller.signal,s=>{if(!controller.signal.aborted)setStage(s)},previous):await callQuery(question, live, token, offline&&!live?{strategy,documentId}:null,controller.signal,previous);
      if(!controller.signal.aborted){
        setResult(next);
        if(live&&next.ok&&next.kind==='json'&&!queryIncomplete(next)&&question.length<=400&&!previous){
          setPreviousQuestion(question);setUsePrevious(false);
        }
      }
    } finally {
      if(!controller.signal.aborted)setBusy(false);
    }
  }
  function cancelQuery(){
    queryRequest.current?.abort();setBusy(false);setCancelled(true);
  }

  return (
    <Workspace>
      <section id="query" className="lab-panel">
      <div className="panel-body">
      <form className="task-form" onSubmit={ask} aria-busy={busy}>
        <PaneHeading title="질문 작성"/>
        <label className="field-label" htmlFor="rag-question">질문 <small>{question.length} / 1000</small></label>
        <textarea id="rag-question" rows={4} placeholder="예: 작업 현장에서 안전모 착용 기준은 무엇인가요?" required maxLength={1000} disabled={busy} value={question} onChange={(e) => {setQuestion(e.target.value);setResult(null);}} />
        <ModeControl live={live} setLive={changeLive} busy={busy} offline={offline}/>
        {!live&&<div className="field-group quality-controls">
          <SelectField id="rag-quality-mode" label="검색 실행 방식" value={offline?'offline':'mock'} disabled={busy} onChange={v=>changeOffline(v==='offline')} options={[{value:'mock',label:'MOCK · 연결 확인'},{value:'offline',label:'OFFLINE · 합성 문서 검색'}]}/>
          {offline&&<>
            <SelectField id="quality-strategy" label="검색 전략" value={strategy} disabled={busy} onChange={v=>{setStrategy(v);setResult(null)}} options={[{value:'hybrid',label:'Hybrid · 벡터 + 키워드'},{value:'baseline',label:'Vector · 로컬 기준선'}]}/>
            <SelectField id="quality-document" label="검색 문서" value={documentId} disabled={busy||catalogStatus!=='ready'} onChange={v=>{setDocumentId(v);setResult(null)}} options={[{value:'',label:'전체 합성 문서'},...catalog.map(d=>({value:d.id,label:d.source+' ('+d.chunks+'개)'}))]}/>
            {catalogStatus==='loading'&&<p className="field-hint" role="status">문서 목록 확인 중…</p>}
            {catalogStatus==='error'&&<div className="catalog-error"><p className="field-hint">목록을 불러오지 못했어요. 전체 문서 검색은 가능해요.</p><button type="button" onClick={()=>setCatalogAttempt(n=>n+1)}>목록 다시 불러오기</button></div>}
          </>}
        </div>}
        {live && <div className="field-group"><label className="field-label" htmlFor="rag-token">서비스 인증 토큰</label><input id="rag-token" type="password" autoComplete="off" placeholder="인증 토큰을 입력하세요." disabled={busy} value={token} onChange={(e) => {setToken(e.target.value);setPreviousQuestion('');setUsePrevious(false);setResult(null);}} /></div>}
        {live&&previousQuestion&&<div className="field-group context-option"><label><input type="checkbox" checked={usePrevious} disabled={busy} onChange={e=>setUsePrevious(e.target.checked)}/> 이전 질문의 대상과 조건 이어받기</label>{usePrevious&&<><p className="field-hint">이전 질문: {previousQuestion}</p><p className="field-hint">이전 답변은 근거로 사용하지 않아요. 현재 질문에만 답합니다.</p>{previousQuestion.length+question.length+1>1000&&<p role="alert">이전 질문과 현재 질문을 합쳐 1000자 이내로 작성해 주세요.</p>}</>}<button type="button" disabled={busy} onClick={()=>{setPreviousQuestion('');setUsePrevious(false)}}>이전 질문 지우기</button></div>}
        <div className="actions"><button className="primary" disabled={busy||!question.trim()||(live&&!token.trim())||(live&&usePrevious&&previousQuestion.length+question.length+1>1000)}>{busy ? '실행 중…' : '질문하기'}</button>{busy&&<button type="button" onClick={cancelQuery}>결과 기다리기 중단</button>}</div>
        {!offline&&<div className="progress-option"><button type="button" aria-pressed={progressEnabled} disabled={busy} onClick={()=>{setProgressEnabled(v=>!v);setResult(null)}}>{progressEnabled?'진행 단계 표시 켜짐':'진행 단계 표시 꺼짐'}</button><p className="field-hint">선택 기능 · LIVE에서는 서버 설정이 필요해요. 실패 시 자동 재요청하지 않아요.</p></div>}
        <SafetyNotice/>
      </form>
      <div className="result-pane" data-empty={!busy&&!result} aria-busy={busy}><PaneHeading title="답변 및 근거" result/>
      {busy && <QueryProgress stage={stage}/>} 
      {cancelled&&!result&&!busy&&<p role="status" className="plain-explanation">결과 기다리기를 중단했어요. 이미 서버에서 시작한 요청이나 과금은 취소되지 않을 수 있어요.</p>}
      {!result && !busy && <EmptyResult title="질문을 입력해 보세요" suggestions={offline?['사다리 각도는 몇 도인가요?','사다리 각도는 몇 도인가요? 서울 날씨는 무엇인가요?','오늘 서울 날씨는?']:['작업 현장에서 안전모 착용 기준은 무엇인가요?','고소 작업 전 확인해야 할 안전수칙은 무엇인가요?']} onChoose={q=>{setQuestion(q);document.getElementById('rag-question')?.focus();}}>RAG 답변과 참고 근거가 이곳에 표시돼요. 추천 질문을 선택해 시작할 수도 있어요.</EmptyResult>}
      {result && (
        <section className="result-content">
          <p id="status" role="status" data-kind={result.kind} data-http-status={result.status ?? ''}
             data-tone={!result.ok||result.kind!=='json'||queryIncomplete(result)?'error':mockConnection(result)?'success':queryPartial(result)?'warning':result.body?.mode==='OFFLINE'?(result.body.decision==='ANSWER'?'success':'warning'):queryHeld(result)?'warning':'success'}>
            {!result.ok?(result.kind==='network'?'네트워크 오류':result.kind==='protocol'?'응답 검증 오류':'요청 실패'):result.kind!=='json'?'응답 형식 오류':queryIncomplete(result)?'답변 생성 미완료':mockConnection(result)?'연결 확인 완료':queryPartial(result)?(result.body?.recovery_status==='EXTRACTIVE_CANDIDATE'?'검토할 원문 확보':result.body?.recovery_status==='DIRECT_EXCERPT'?'원문 조회 완료':'일부 답변 확보'):result.body?.mode==='OFFLINE'?({ANSWER:'원문 발췌 확보',PARTIAL:'일부 근거 확보',ABSTAIN:'답변 보류'})[result.body.decision]||'결과 확인':queryHeld(result)?(budgetHeld(result)?'토큰 예산 초과 예상':result.body?.mode==='MOCK'?'연결 확인 완료':'답변 보류'):'응답 완료'}
            {result.body?.mode&&<span className="http-label">{result.body.mode}</span>}
          </p>
          {(result.body?.materials ?? []).filter((m) => m.material === 'synthetic').length > 0 && (
            <p id="material-notice" role="note" className="material-notice">
              합성 교육 자료를 근거로 한 답변입니다. 실제 법령이나 산업안전 기준이 아닙니다.
              {[...new Set(result.body.materials.filter((m) => m.notice).map((m) => m.notice))].map((n) => (
                <span key={n} className="agent-notice">문서 고지: {n}</span>
              ))}
            </p>
          )}
          <ResponseError result={result}/>
          {mockConnection(result)?<section className="mock-result" aria-labelledby="mock-result-title"><div><h4 id="mock-result-title">연결이 정상이에요</h4><p className="plain-explanation">MOCK에서는 실제 문서 검색과 모델 호출을 하지 않아요. 실제 답변의 정확도를 확인한 것은 아니에요.</p></div><dl className="mock-metrics"><div><dt>외부 임베딩 호출</dt><dd>0회</dd></div><div><dt>모델 호출</dt><dd>0회</dd></div><div><dt>조회 근거</dt><dd>0개</dd></div></dl><p className="field-hint">실제 답변이 필요하다면 승인된 범위에서 LIVE 모드를 선택하세요.</p></section>:queryHeld(result)&&!budgetHeld(result)&&result.body?.mode!=='OFFLINE'&&<p className="plain-explanation">검색된 자료만으로는 답변에 필요한 근거를 충분히 확인할 수 없어요. 질문을 구체화하거나 관련 문서를 확인해 보세요.</p>}
          {result.ok&&result.kind!=='json'&&<p className="error-explanation">서버가 JSON 형식으로 응답하지 않았어요. 실행 상세에서 HTTP 상태를 확인하세요.</p>}
          {result.body?.recovery_status==='EXTRACTIVE_CANDIDATE'&&<p role="note">답변 대신 질문과 일치하는 원문 일부를 보여드려요. 의미적 정확성이나 전체 조건을 확인한 결과는 아니에요.</p>}
          {result.body?.recovery_status==='DIRECT_EXCERPT'&&<p role="note">요청한 원문을 그대로 보여드려요. 모델이 해석한 답변이 아니며 자료의 성격과 현장 적용 여부를 확인하세요.</p>}
          {result.body?.verification_status==='REJECTED'&&<p className="plain-explanation" role="note">생성된 답변이 근거 검증을 통과하지 못해 표시하지 않았어요.</p>}
          {budgetHeld(result)&&<p role="note" className="plain-explanation">현재 근거를 유지하면 설정된 토큰 한도를 넘을 수 있어 모델 호출을 중단했어요. 한 가지 질문으로 나누면 다시 검색할 수 있어요.</p>}
          {queryIncomplete(result)&&<p className="error-explanation">모델의 답변이 완료되지 않았어요. 미완성 내용을 표시하지 않습니다. 실행 상세를 확인하세요.</p>}
          {queryHeld(result)&&!queryIncomplete(result)&&result.body?.source_review?.status==='REVIEW_ONLY'&&typeof result.body.source_review.excerpt==='string'&&<details className="review-candidate"><summary>관련 원문 확인 · 검증된 답변 아님</summary><div className="detail-inner"><p className="field-hint">검색된 자료에서 찾은 일부 문장입니다. 정답이나 현장 적용 기준으로 확인된 내용은 아니에요.</p><blockquote>{result.body.source_review.excerpt}</blockquote><p className="quality-source">{result.body.source_review.source||'출처 미확인'} · {result.body.source_review.page??'—'}페이지</p></div></details>}
          {!mockConnection(result)&&!queryIncomplete(result)&&typeof result.body?.answer==='string' && <div className="answer-block"><h4>답변</h4><AnswerMarkdown id="rag-answer" answer={result.body.answer} sources={result.body.sources} citedIds={result.body.cited_source_ids} anchorPrefix="rag"/></div>}
          {!mockConnection(result)&&(result.body?.mode==='OFFLINE'&&result.ok?<QualityResult body={result.body}/>:<Evidence sources={result.body?.sources} anchorPrefix="rag" citedIds={result.body?.cited_source_ids} label={result.body?.mode==="LIVE"?"검색된 자료":"참고 근거"}/>)}
          {result.ok&&result.body?.mode==='LIVE'&&<SourcePdfAccess sources={result.body.sources}/>}
          {result.ok&&!queryIncomplete(result)&&<LivePerformance body={result.body}/>}
          <RawResult body={result.body} status={result.status} kind={result.kind} traceId={result.traceId} id="body"><Metrics items={ [['실행 모드',result.body?.mode],['질문 분류',({regulation:'안전 기준 · 법령',prevention:'안전 예방'})[result.body?.route]],['검색 전략',result.body?.strategy],['로컬 검색 횟수',result.body?.usage?.search_calls],['문맥 글자 수',result.body?.usage?.context_chars],['실행 시간 (ms)',result.body?.usage?.elapsed_ms],
['DB 사전 검사 (ms)',result.body?.usage?.timings_ms?.db_preflight],
['질문 분석 및 임베딩 (ms)',result.body?.usage?.timings_ms?.embedding],
['DB 검색 (ms)',result.body?.usage?.timings_ms?.db_search],
['DB 연결 종료 (ms)',result.body?.usage?.timings_ms?.db_connection_release],
['DB 연결 재사용',result.body?.usage?.retrieval?.connection_reused],
['개인 DB 검색 정책',result.body?.usage?.retrieval?.ranking],
['선정 근거 수',result.body?.usage?.retrieval?.selected],
['키워드 검색 횟수',result.body?.usage?.retrieval?.keyword_search_queries],
['선정 근거 상한',result.body?.usage?.retrieval?.final_k],
['로컬 재정렬',result.body?.usage?.retrieval?.reranker],
['선정 문맥 글자 수',result.body?.usage?.retrieval?.context_chars],
['근거 검증 상태',({PASSED:'설정된 검사 통과',REJECTED:'검사 불합격',NOT_APPLICABLE:'검사 대상 없음'})[result.body?.verification_status]||result.body?.verification_status],
['복구 상태',({PARSE_REJECTED:'구조화 출력 보류',EXTRACTIVE_CANDIDATE:'원문 발췌로 일부 복구',DIRECT_EXCERPT:'명시적 원문 조회 · 모델 미호출'})[result.body?.recovery_status]],
['인접 문맥 추가',result.body?.usage?.retrieval?.adjacent_context_added],
['참조 연결 상태',({COMPLETE:'연결 근거 확보',NO_LINKED_EVIDENCE:'연결 근거 없음',CONTEXT_LIMIT:'문맥 한도 초과',AMBIGUOUS_REFERENCE:'참조 불명확',NO_REFERENCE:'참조 없음',INVALID_IDENTIFIER:'식별자 오류'})[result.body?.usage?.retrieval?.hop_status]],
['기존 연결 근거 재사용',result.body?.usage?.retrieval?.reused_linked_evidence],
['DB 사전 검사 최적화',result.body?.usage?.retrieval?.fast_preflight],
['임베딩 캐시 적중',result.body?.usage?.retrieval?.embedding_cache_hits],
['근거 선정 (ms)',result.body?.usage?.timings_ms?.evidence_selection],
['NLI 대기 (ms)',result.body?.verification_metrics?.wait_ms],
['NLI 실행 (ms)',result.body?.verification_metrics?.execution_ms],
['NLI 평가 창 수',result.body?.verification_metrics?.windows],
['NLI 토큰 한도',result.body?.verification_metrics?.token_limit],
['모델 및 검증 (ms)',result.body?.usage?.timings_ms?.llm],
['입력 토큰',result.body?.usage?.input_tokens],
['출력 토큰',result.body?.usage?.output_tokens],
['답변 판정',result.body?.answer_status],
['외부 임베딩 호출',result.body?.usage?.embedding_calls],['모델 호출',result.body?.usage?.llm_calls]] }/></RawResult>
        </section>
      )}
      </div></div></section>
      <AgentPanel />
      <DocumentRegistration />
      <CrudPanel />
      <QualityPanel />
    </Workspace>
  );
}

createRoot(document.getElementById('root')).render(<App />);

