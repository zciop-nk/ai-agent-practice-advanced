import CrudPanel from './CrudPanel.jsx';
import React, { useState, useEffect } from 'react';
import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css';
import './workspace.css';
import { createRoot } from 'react-dom/client';


const modules = [
  {id:'query', number:'01', title:'RAG 질의', desc:'근거 기반 답변', icon:'search'},
  {id:'agent', number:'02', title:'Agent 실행', desc:'추론과 검증', icon:'agent'},
  {id:'documents', number:'03', title:'문서 등록', desc:'PDF 처리', icon:'file'},
  {id:'database', number:'04', title:'데이터 관리', desc:'Supabase CRUD', icon:'database'},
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
function Icon({name}) {return <svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>;}
function PanelHeading({id,title,children}) {
 const m=modules.find(x=>x.id===id);
 return <header className="panel-heading"><Icon name={m.icon}/><div><h2>{id==='query'?'질문 작성':id==='agent'?'실행 설정':id==='documents'?'등록할 문서':title}</h2><p>{children}</p></div></header>;
}
function EmptyResult({children}) {return <div className="empty-result"><span aria-hidden="true" className="empty-symbol"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M4 5h16v14H4zM8 10h8M8 14h5"/></svg></span><div><strong>아직 실행 결과가 없습니다</strong><p>{children}</p></div></div>;}
function ModeControl({live,setLive,busy}) {
 return <div className="mode-field"><span className="field-label">실행 모드</span><label className="mode-control"><input type="checkbox" checked={live} disabled={busy} onChange={e=>setLive(e.target.checked)}/><span>실제 모델 사용 (LIVE)</span></label><p className="field-hint">{live?'LIVE는 승인된 환경에서만 실행할 수 있습니다.':'현재 모드: MOCK · 테스트 모드'}</p></div>;
}
function Metrics({items}) {
 const valid=items.filter(([,v])=>v!==undefined&&v!==null&&v!=='');
 return valid.length>0?<dl className="metrics" data-count={valid.length}>{valid.map(([k,v])=><div key={k}><dt>{k}</dt><dd>{String(v)}</dd></div>)}</dl>:null;
}
function queryHeld(result){return result?.ok&&Array.isArray(result.body?.sources)&&result.body.sources.length===0;}
function agentTone(r){return r.status==="ABSTAINED"||r.decision==="ABSTAIN"?"warning":["CANCELLED","CANCELED","RUNNING","PENDING"].includes(r.status)?"neutral":r.status==="DONE"?(r.decision==="ANSWER"?"success":"warning"):"error";}
function agentStatus(s){return ({DONE:"실행 완료",ABSTAINED:"답변 보류",RUNNING:"실행 중",PENDING:"대기 중",CANCELLED:"취소됨",CANCELED:"취소됨",FAILED:"실행 실패",ERROR:"실행 오류"})[s]||s;}
function Evidence({sources,usage}) {
 return <div className="evidence">{Array.isArray(sources)&&<section className="evidence-section"><h4>참고 근거 <span>{sources.length}개</span></h4>{sources.length===0?<p className="field-hint">조회된 근거가 없습니다.</p>:<ol className="source-list">{sources.map((s,i)=><li key={i}><span className="source-number">{String(i+1).padStart(2,'0')}</span><div><strong>{s.source||s.document_id||s.id||'출처 미표시'}</strong><p>{[s.page!=null?'페이지 '+s.page:null,s.material,s.version!=null?'버전 '+s.version:null].filter(Boolean).join(' · ')}</p></div></li>)}</ol>}</section>}{usage&&<Metrics items={ [['임베딩 호출',usage.embedding_calls],['모델 호출',usage.llm_calls]] }/>}</div>;
}
function ResponseError({result}) {
 if(result.ok)return null;
 const detail=result.body?.detail;
 const message=result.kind==='network'?'서버 연결을 확인한 뒤 다시 시도하세요.':result.status===401||result.status===403?'인증 토큰과 기능 활성화 설정을 확인하세요.':result.status===503?'서버 또는 연결 설정을 확인하세요.':typeof detail==='string'?detail:'원본 응답에서 오류 정보를 확인하세요.';
 return <p className="error-explanation">{message}</p>;
}

function Workspace({children}) {
 const [theme,setTheme]=useState(()=>{try{return localStorage.getItem('safety-lab-theme')==='dark'?'dark':'light';}catch{return 'light';}});
 const readPage=()=>{const key=window.location.hash.slice(1);return modules.some(m=>m.id===key)?key:'query';};
 const [active,setActive]=useState(readPage);
 useEffect(()=>{document.documentElement.dataset.theme=theme;document.querySelector('meta[name="theme-color"]')?.setAttribute('content',theme==='dark'?'#191b20':'#fafafa');try{localStorage.setItem('safety-lab-theme',theme);}catch{}},[theme]);
 useEffect(()=>{const update=()=>setActive(readPage());window.addEventListener('hashchange',update);window.addEventListener('popstate',update);return ()=>{window.removeEventListener('hashchange',update);window.removeEventListener('popstate',update);};},[]);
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
    <a className="brand" href="#query" onClick={e=>navigate(e,'query')}><img src="/favicon.svg" alt="" width="32" height="32"/><span><strong>산업안전 AI</strong><small>SAFETY KNOWLEDGE</small></span></a>
    <nav className="top-nav" aria-label="주요 기능">{modules.map(m=><a key={m.id} className={'nav-link '+(active===m.id?'is-active':'')} aria-current={active===m.id?'page':undefined} href={'#'+m.id} onClick={e=>navigate(e,m.id)}>{m.title}</a>)}</nav>
    <button className="theme-button" type="button" onClick={()=>setTheme(t=>t==='dark'?'light':'dark')} aria-label={theme==='dark'?'라이트 모드로 변경':'다크 모드로 변경'} title={theme==='dark'?'라이트 모드':'다크 모드'}><Icon name={theme==='dark'?'sun':'moon'}/></button>
   </div>
  </header>
  <main id="main-content" className="content" data-page={active} tabIndex={-1}>
   <header className="intro">
    <div className="intro-meta"><span className="eyebrow">산업안전 지식 검색</span></div>
    <h1>{current.title}</h1>
    <p>{({query:'산업안전 질문을 입력하고 검색된 근거와 답변을 확인하세요.',agent:'복합 질문을 실행하고 추론 과정과 근거 검증 결과를 확인하세요.',documents:'PDF를 등록하고 문서 처리 결과를 확인하세요.',database:'데이터베이스 레코드를 등록하고 관리하세요.'})[active]}</p>
    
   </header>
   {(active==='query'||active==='agent')&&<div className="safety-note"><span aria-hidden="true">!</span><p>AI 응답은 참고용입니다. 현장 적용 전 관련 기준과 전문가 검토가 필요합니다.</p></div>}
   <div className="pages">{pages.map((page,i)=><div className="task-page" key={modules[i].id} hidden={active!==modules[i].id}>{page}</div>)}</div>
   <footer className="footer"><span>산업안전 AI</span><span>현장 적용 전 관련 기준 및 전문가 검토 필요</span></footer>
  </main>
 </div>;
}

// Turns a fetch outcome into one of: network failure, HTTP response with JSON body, HTTP response without JSON body.
async function callQuery(question, live, token) {
  let response;
  try {
    response = await fetch('/api/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(live ? { Authorization: 'Bearer ' + token } : {}) },
      body: JSON.stringify({ question, live }),
    });
  } catch {
    return { kind: 'network', status: null, body: null };
  }
  const text = await response.text();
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
  return (
    <section id="documents" className="lab-panel">
      <div className="panel-body split-workspace">
      <form className="task-form" onSubmit={submit} aria-busy={busy}>
        <header className="pane-heading"><h2>등록할 문서</h2><p>온라인 처리 한도를 넘거나 OCR이 필요한 문서는 로컬 처리로 안내합니다.</p></header>
        <span id="document-file-label" className="field-label">PDF 파일 <small>1개 선택</small></span>
        <div className="file-field">
          <input id="document-file" aria-labelledby="document-file-label" className="visually-hidden" type="file" accept="application/pdf,.pdf" disabled={busy} onChange={e=>{setFile(e.target.files?.[0]??null);setResult(null);}}/>
          <label className="upload-target" htmlFor="document-file"><Icon name="file"/><span><strong>{file?file.name:'PDF 파일 선택'}</strong><small>{file?Math.max(1,Math.round(file.size/1024))+' KB · 클릭하여 변경':'한 번에 PDF 파일 1개를 등록할 수 있습니다.'}</small></span><span className="upload-action">{file?'변경':'파일 선택'}</span></label>
        </div>
        <label className="field-label" htmlFor="document-token">서비스 인증 토큰</label>
        <input id="document-token" type="password" autoComplete="off" placeholder="인증 토큰을 입력하세요." disabled={busy} value={token} onChange={(e) => setToken(e.target.value)} />
        <div className="actions"><button className="primary" disabled={busy || !file || !token.trim()}>{busy ? '처리 중…' : '문서 등록'}</button></div>
      </form>
      <div className="result-pane" aria-busy={busy}><header className="pane-heading"><h3>처리 결과</h3><p>문서의 등록 상태와 처리 정보를 확인하세요.</p></header>
      {busy && <p className="working" role="status">PDF를 처리하고 있습니다…</p>}
      {result && (
        <div>
          <p id="doc-status" role="status" data-doc-status={docStatus ?? ''} data-http-status={result.status ?? ''}
             data-tone={docStatus==='LOCAL_REQUIRED'?'warning':docStatus==='DUPLICATE'?'neutral':result.ok&&docStatus==='DONE'?'success':'error'}>
            {result.kind === 'network' ? '네트워크 오류' : (({DONE:'등록 완료',LOCAL_REQUIRED:'로컬 처리 필요',DUPLICATE:'중복 문서'})[docStatus]??docStatus??'등록 실패')}{result.status!=null&&<span className="http-label">HTTP {result.status}</span>}
            {result.body?.reason ? ` · ${result.body.reason}` : ''}
          </p>
          {!['LOCAL_REQUIRED','DUPLICATE'].includes(docStatus)&&<ResponseError result={result}/>}
          {docStatus==='LOCAL_REQUIRED'&&<p className="field-hint">온라인 등록 대상이 아닙니다. 로컬 처리로 전환하세요.</p>}
          {docStatus==='DUPLICATE'&&<p className="field-hint">이미 등록된 동일 문서입니다.</p>}
          {result.body&&<Metrics items={ [['문서 ID',result.body.document_id],['처리 모드',result.body.mode],['페이지',result.body.gate?.page_count],['파서',result.body.gate?.parser],['청크 수',result.body.chunks],['저장 횟수',result.body.store_writes]] }/>}
          {typeof result.body?.message==='string'&&<p className="field-hint">{result.body.message}</p>}
          {result.body !== null && <details><summary>원본 API 응답</summary><pre id="doc-body">{JSON.stringify(result.body, null, 2)}</pre></details>}
        </div>
      )}
      {!result && !busy && <EmptyResult>PDF를 선택하고 등록하면 처리 상태가 표시됩니다.</EmptyResult>}
      </div></div>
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
  let buf = '';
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
      if (kind && data) onEvent(kind, JSON.parse(data));
    }
  }
  return { status: r.status };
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

  const synthetic = (result?.materials ?? []).some((m) => m.material === 'synthetic');
  const unclassified = (result?.materials ?? []).some((m) => m.material === 'unclassified');
  return (
    <section id="agent" className="lab-panel">
      <PanelHeading id="agent" title="Agent 실행">LangGraph · 복합 질문 분해, 병렬 검색, 근거 검증 및 체크포인트</PanelHeading>
      <div className="panel-body">
      <form className="task-form" onSubmit={run} aria-busy={busy}>
        <label className="field-label" htmlFor="agent-question">복합 질문 <small>{question.length} / 1000</small></label>
        <textarea id="agent-question" rows={4} placeholder="여러 조건을 포함한 질문을 입력하세요." required maxLength={1000} disabled={busy} value={question} onChange={(e) => setQuestion(e.target.value)} />
        <div className="settings-row">
          <ModeControl live={live} setLive={setLive} busy={busy}/>
          <div className="user-field"><label className="field-label" htmlFor="agent-user">사용자 ID</label><input id="agent-user" placeholder="사용자 ID" value={user} disabled={busy} onChange={e=>setUser(e.target.value)}/><p className="field-hint">실행 기록을 구분하는 식별자</p></div>
        </div>
        {live && <div className="field-group"><label className="field-label" htmlFor="agent-token">서비스 인증 토큰</label><input id="agent-token" type="password" autoComplete="off" placeholder="인증 토큰을 입력하세요." disabled={busy} value={token} onChange={(e) => setToken(e.target.value)} /></div>}
        <div className="actions"><button id="agent-run" className="primary" disabled={busy||!question.trim()||(live&&!token.trim())}>{busy ? '실행 중…' : 'Agent 실행'}</button>
        <button type="button" disabled={!threadId||actionBusy} onClick={() => action('status')}>상태</button>
        <button type="button" disabled={!threadId || !busy || actionBusy} onClick={() => action('cancel')}>취소</button>
        <button type="button" disabled={!threadId || busy || actionBusy} onClick={() => action('resume')}>재개</button></div>
      </form>
      <div className="result-pane" data-empty={!busy&&!result&&!error&&!threadId} aria-busy={busy}><h3>실행 및 검증 결과</h3>
      {busy && <p className="working" role="status">Agent를 실행하고 있습니다…</p>}
      {!result && !busy && !error && !threadId && <EmptyResult>실행하면 단계별 진행 내역과 근거 검증 결과가 표시됩니다.</EmptyResult>}
      {result && (
        <div>
          <p id="agent-status" role="status" data-status={result.status} data-decision={result.decision ?? ''}
             data-tone={agentTone(result)}>
            {agentStatus(result.status)}{result.decision==='ABSTAIN'&&result.reason==='NO_EVIDENCE'?' · 확인된 근거 없음':''}
          </p>
          {synthetic && (
            <p id="agent-material-notice" role="note" style={{ background: '#fef3c7', padding: '0.5rem', fontWeight: 600 }}>
              합성 교육 자료를 근거로 한 답변입니다. 실제 법령이나 산업안전 기준이 아닙니다.
            </p>
          )}
          {unclassified && (
            <p role="note" style={{ background: '#e0e7ff', padding: '0.5rem' }}>분류되지 않은 자료가 포함되어 있습니다. 실제 기준으로 간주하지 마십시오.</p>
          )}
          {result.decision==='ABSTAIN'&&<div className="answer-block"><h4>보류 안내</h4><p>{result.reason==='NO_EVIDENCE'?'확인된 근거가 충분하지 않아 답변을 제공하지 않습니다. 질문을 구체화하거나 관련 문서를 등록해 보세요.':'근거 검증을 통과하지 못해 답변을 제공하지 않습니다. 실행 상세를 확인하세요.'}</p></div>}
          {result.answer && <div className="answer-block"><h4>답변</h4><p id="agent-answer">{result.answer}</p></div>}
          <Evidence sources={result.sources}/>
          <section className="technical-summary"><h4>실행 정보</h4><Metrics items={ [['질문 유형',({simple:'단일 질문',complex:'복합 질문'})[result.qtype]||result.qtype],['서브에이전트',Array.isArray(result.subagents)?result.subagents.length:undefined],['임베딩 호출',result.usage?.embedding_calls],['모델 호출',result.usage?.llm_calls]] }/></section>
          {(result.unanswered ?? []).length > 0 && <p>근거가 없어 답하지 못한 부분: {result.unanswered.join(', ')}</p>}
          <details><summary>근거·검증·사용량</summary>
            <pre id="agent-body" style={{ whiteSpace: 'pre-wrap', fontSize: 12 }}>
              {JSON.stringify({ status:result.status, decision:result.decision, reason:result.reason, qtype:result.qtype, sources: result.sources, verification: result.verification, usage: result.usage,
                                subagents: result.subagents, context: result.context }, null, 2)}
            </pre>
          </details>
        </div>
      )}
      {(threadId||nodes.length>0||error||actionResult)&&<div className="agent-history">      {threadId && <p className="thread-id">thread_id={threadId}</p>}
      {nodes.length > 0 && (
        <ol id="agent-nodes" style={{ fontSize: 13 }}>
          {nodes.map((n, i) => <li key={i}>{n.node}{n.status ? ` · ${n.status}` : ''}</li>)}
        </ol>
      )}
      {error && <p role="alert" className="error-explanation">{error}</p>}
      {actionResult&&<div className="action-result"><p role="status" data-tone={actionResult.ok?'success':'error'}>{({status:'상태 확인',cancel:'취소 요청',resume:'재개'})[actionResult.kind]} · {actionResult.ok?'요청 성공':'요청 실패'} · HTTP {actionResult.status??'응답 없음'}</p><Metrics items={ [['실행 상태',agentStatus(actionResult.body?.status)],['취소 상태',actionResult.body?.cancel]] }/><details><summary>요청 응답 상세</summary><pre>{JSON.stringify(actionResult.body,null,2)}</pre></details></div>}
</div>}
      </div></div>
    </section>
  );
}

function App() {
  const [question, setQuestion] = useState('');
  const [live, setLive] = useState(false);
  const [token, setToken] = useState('');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  async function ask(e) {
    e.preventDefault();
    setBusy(true);setResult(null);
    try {
      setResult(await callQuery(question, live, token));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Workspace>
      <section id="query" className="lab-panel">
      <PanelHeading id="query" title="RAG 질의">검색된 근거에 기반한 답변과 API 응답을 확인합니다.</PanelHeading>
      <div className="panel-body">
      <form className="task-form" onSubmit={ask} aria-busy={busy}>
        <label className="field-label" htmlFor="rag-question">질문 <small>{question.length} / 1000</small></label>
        <textarea id="rag-question" rows={4} placeholder="예: 작업 현장에서 안전모 착용 기준은 무엇인가요?" required maxLength={1000} disabled={busy} value={question} onChange={(e) => setQuestion(e.target.value)} />
        <ModeControl live={live} setLive={setLive} busy={busy}/>
        {live && <div className="field-group"><label className="field-label" htmlFor="rag-token">서비스 인증 토큰</label><input id="rag-token" type="password" autoComplete="off" placeholder="인증 토큰을 입력하세요." disabled={busy} value={token} onChange={(e) => setToken(e.target.value)} /></div>}
        <div className="actions"><button className="primary" disabled={busy||!question.trim()||(live&&!token.trim())}>{busy ? '실행 중…' : '질문하기'}</button></div>
      </form>
      <div className="result-pane" data-empty={!busy&&!result} aria-busy={busy}><h3>답변 및 근거</h3>
      {busy && <p className="working" role="status">질문을 처리하고 있습니다…</p>}
      {!result && !busy && <EmptyResult>질문을 실행하면 답변 및 근거를 확인할 수 있습니다.</EmptyResult>}
      {result && (
        <section>
          <p id="status" role="status" data-kind={result.kind} data-http-status={result.status ?? ''}
             data-tone={!result.ok?'error':Array.isArray(result.body?.sources)&&result.body.sources.length===0?'warning':'success'}>
            {queryHeld(result)?'답변 보류 · 확인된 근거 없음':result.ok?'응답 완료':result.kind==='network'?'네트워크 오류':'요청 실패'}
            {result.status!=null&&<span className="http-label">HTTP {result.status}</span>}
          </p>
          {(result.body?.materials ?? []).filter((m) => m.material === 'synthetic').length > 0 && (
            <p id="material-notice" role="note" style={{ background: '#fef3c7', padding: '0.5rem', fontWeight: 600 }}>
              합성 교육 자료를 근거로 한 답변입니다. 실제 법령이나 산업안전 기준이 아닙니다.
              {[...new Set(result.body.materials.filter((m) => m.notice).map((m) => m.notice))].map((n) => (
                <span key={n} style={{ display: 'block', fontWeight: 400 }}>문서 고지: {n}</span>
              ))}
            </p>
          )}
          <ResponseError result={result}/>
          {typeof result.body?.answer==='string' && <div className="answer-block"><h4>{queryHeld(result)?'보류 안내':'답변'}</h4><p>{queryHeld(result)?'확인된 근거가 충분하지 않아 답변을 제공하지 않습니다. 질문을 구체화하거나 관련 문서를 등록해 보세요.':result.body.answer}</p></div>}
          <Evidence sources={result.body?.sources}/>
          <section className="technical-summary"><h4>실행 정보</h4><Metrics items={ [['실행 모드',result.body?.mode],['분류',({regulation:'법령',prevention:'예방'})[result.body?.route]||result.body?.route],['임베딩 호출',result.body?.usage?.embedding_calls],['모델 호출',result.body?.usage?.llm_calls],['추적 ID',result.traceId]] }/></section>
          {result.body !== null && <details><summary>원본 API 응답</summary><pre id="body">{JSON.stringify(result.body, null, 2)}</pre></details>}
        </section>
      )}
      </div></div></section>
      <AgentPanel />
      <DocumentRegistration />
      <CrudPanel />
    </Workspace>
  );
}

createRoot(document.getElementById('root')).render(<App />);

