import CrudPanel from './CrudPanel.jsx';
import React, { useState, useEffect } from 'react';
import './workspace.css';
import { createRoot } from 'react-dom/client';


const modules = [
  {id:'query', number:'01', title:'RAG 질의', desc:'근거 기반 답변', icon:'search'},
  {id:'agent', number:'02', title:'Agent 실행', desc:'추론과 검증', icon:'agent'},
  {id:'documents', number:'03', title:'문서 등록', desc:'PDF 처리', icon:'file'},
  {id:'database', number:'04', title:'데이터 등록', desc:'Supabase INSERT', icon:'database'},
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
 return <header className="panel-heading"><Icon name={m.icon}/><div><h2>{id==='query'?'질문 작성':id==='agent'?'실행 설정':title}</h2><p>{children}</p></div></header>;
}
function EmptyResult({children}) {return <div className="empty-result"><span aria-hidden="true" className="empty-symbol">↳</span><div><strong>아직 실행 결과가 없습니다</strong><p>{children}</p></div></div>;}
function Workspace({children}) {
 const [theme,setTheme]=useState(()=>{try{return localStorage.getItem('safety-lab-theme')==='dark'?'dark':'light';}catch{return 'light';}});
 const readPage=()=>{const key=window.location.hash.slice(1);return modules.some(m=>m.id===key)?key:'query';};
 const [active,setActive]=useState(readPage);
 useEffect(()=>{document.documentElement.dataset.theme=theme;document.querySelector('meta[name="theme-color"]')?.setAttribute('content',theme==='dark'?'#191b20':'#faf9f6');try{localStorage.setItem('safety-lab-theme',theme);}catch{}},[theme]);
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
  <a className="skip" href="#main-content">본문으로 이동</a>
  <header className="site-header">
   <div className="header-inner">
    <a className="brand" href="#query" onClick={e=>navigate(e,'query')}><img src="/favicon.svg" alt="" width="32" height="32"/><span><strong>산업안전 AI</strong><small>ADVANCED RAG LAB</small></span></a>
    <nav className="top-nav" aria-label="실습 기능">{modules.map(m=><a key={m.id} className={'nav-link '+(active===m.id?'is-active':'')} aria-current={active===m.id?'page':undefined} href={'#'+m.id} onClick={e=>navigate(e,m.id)}>{m.title}</a>)}</nav>
    <button className="theme-button" type="button" onClick={()=>setTheme(t=>t==='dark'?'light':'dark')} aria-label={theme==='dark'?'라이트 모드로 변경':'다크 모드로 변경'} title={theme==='dark'?'라이트 모드':'다크 모드'}><Icon name={theme==='dark'?'sun':'moon'}/></button>
   </div>
  </header>
  <main id="main-content" className="content">
   <header className="intro">
    <div className="intro-meta"><span className="eyebrow">KANT AX · ADVANCED RAG</span><span className="lab-tag"><span className="signal"/> 교육용 PoC</span></div>
    <h1>{current.title}<span className="accent-period">.</span></h1>
    <p>{({query:'산업안전 질문을 입력하고 검색된 근거와 답변을 확인하세요.',agent:'복합 질문을 실행하고 추론 과정과 근거 검증 결과를 확인하세요.',documents:'PDF를 등록하고 문서 처리 결과를 확인하세요.',database:'개인 데이터베이스에 실습 데이터를 등록하고 응답을 검증하세요.'})[active]}</p>
    <span className="section-index" aria-hidden="true">{current.number}<small> / 04</small></span>
   </header>
   <div className="safety-note"><span aria-hidden="true">!</span><p>교육용 실습입니다. 실제 현장 안전 판단을 대체하지 않습니다. LIVE는 승인된 환경에서만 사용하세요.</p></div>
   <div className="pages">{pages.map((page,i)=><div className="task-page" key={modules[i].id} hidden={active!==modules[i].id}>{page}</div>)}</div>
   <footer className="footer"><span>산업안전 AI · Advanced RAG Lab</span><span>교육용 프로토타입</span></footer>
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
    if (!file) return;
    setBusy(true);
    try {
      setResult(await registerPdf(file, token));
    } finally {
      setBusy(false);
    }
  }

  const docStatus = result?.body?.status;
  return (
    <section id="documents" className="lab-panel">
      <PanelHeading id="documents" title="문서 등록">요청당 PDF 1개. 크기·쪽수 한도를 넘거나 OCR이 필요하면 LOCAL_REQUIRED로 안내합니다.</PanelHeading>
      <div className="panel-body">
      <form className="task-form" onSubmit={submit} aria-busy={busy}>
        <label className="field-label" htmlFor="document-file">PDF 파일 <small>1개 선택</small></label>
        <div className="file-field"><input id="document-file" type="file" accept="application/pdf,.pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />{file && <p className="field-hint">{file.name} · {Math.max(1,Math.round(file.size/1024))} KB</p>}</div>
        <label className="field-label" htmlFor="document-token">PoC 인증 토큰</label>
        <input id="document-token" type="password" autoComplete="off" placeholder="PoC token" value={token} onChange={(e) => setToken(e.target.value)} />
        <div className="actions"><button className="primary" disabled={busy || !file}>{busy ? '처리 중' : '등록'}</button></div>
      </form>
      <div className="result-pane" aria-busy={busy}><h3>처리 결과</h3>
      {busy && <p className="working" role="status">PDF를 처리하고 있습니다…</p>}
      {result && (
        <div>
          <p id="doc-status" role="status" data-doc-status={docStatus ?? ''} data-http-status={result.status ?? ''}
             style={{ fontWeight: 600, color: result.ok && docStatus === 'DONE' ? '#14532d' : '#991b1b' }}>
            {result.kind === 'network' ? '네트워크 오류' : `HTTP ${result.status} · ${docStatus ?? '오류'}`}
            {result.body?.reason ? ` · ${result.body.reason}` : ''}
          </p>
          {result.body !== null && <details open><summary>등록 결과 · 원본 응답</summary><pre id="doc-body">{JSON.stringify(result.body, null, 2)}</pre></details>}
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

  async function run(e) {
    e.preventDefault();
    setBusy(true); setNodes([]); setResult(null); setError(''); setThreadId('');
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
    if (!threadId || !hdrs) return;
    const q = live ? '?live=true' : '';
    const r = await asJson(await fetch(`/api/agent/runs/${encodeURIComponent(threadId)}${kind === 'status' ? '' : `/${kind}`}${q}`,
      { method: kind === 'status' ? 'GET' : 'POST', headers: hdrs }));
    if (kind === 'status' || !r.ok) setError(`${kind}: HTTP ${r.status} ${JSON.stringify(r.body)}`);
    else setResult(r.body);
  }

  const synthetic = (result?.materials ?? []).some((m) => m.material === 'synthetic');
  const unclassified = (result?.materials ?? []).some((m) => m.material === 'unclassified');
  return (
    <section id="agent" className="lab-panel">
      <PanelHeading id="agent" title="Agent 실행">LangGraph · 복합 질문 분해, 병렬 검색, 근거 검증 및 체크포인트</PanelHeading>
      <div className="panel-body">
      <form className="task-form" onSubmit={run} aria-busy={busy}>
        <label className="field-label" htmlFor="agent-question">복합 질문 <small>{question.length} / 1000</small></label>
        <textarea id="agent-question" rows={4} placeholder="여러 조건을 포함한 질문을 입력하세요." required maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)} />
        <div className="settings-row">
          <label className="mode-control"><input type="checkbox" checked={live} disabled={busy} onChange={(e) => setLive(e.target.checked)} /><span>LIVE (승인된 환경만)<small>{live?'실제 모델 요청':'MOCK · 실습 모드'}</small></span></label>
          <div><label className="field-label" htmlFor="agent-user">사용자</label><input id="agent-user" placeholder="사용자" value={user} onChange={(e) => setUser(e.target.value)} /></div>
        </div>
        {live && <div><label className="field-label" htmlFor="agent-token">PoC 인증 토큰</label><input id="agent-token" type="password" autoComplete="off" placeholder="PoC token" value={token} onChange={(e) => setToken(e.target.value)} /></div>}
        <div className="actions"><button id="agent-run" className="primary" disabled={busy}>{busy ? '실행 중' : 'Agent 실행'}</button>
        <button type="button" disabled={!threadId} onClick={() => action('status')}>상태</button>
        <button type="button" disabled={!threadId || !busy} onClick={() => action('cancel')}>취소</button>
        <button type="button" disabled={!threadId || busy} onClick={() => action('resume')}>재개</button></div>
      </form>
      <div className="result-pane" aria-busy={busy}><h3>실행 및 검증 결과</h3>
      {busy && <p className="working" role="status">Agent를 실행하고 있습니다…</p>}
      {!result && !busy && !error && !threadId && <EmptyResult>실행하면 단계별 진행 내역과 근거 검증 결과가 표시됩니다.</EmptyResult>}
      {threadId && <p className="thread-id">thread_id={threadId}</p>}
      {nodes.length > 0 && (
        <ol id="agent-nodes" style={{ fontSize: 13 }}>
          {nodes.map((n, i) => <li key={i}>{n.node}{n.status ? ` · ${n.status}` : ''}</li>)}
        </ol>
      )}
      {error && <p role="alert" style={{ color: '#991b1b' }}>{error}</p>}
      {result && (
        <div>
          <p id="agent-status" role="status" data-status={result.status} data-decision={result.decision ?? ''}
             style={{ fontWeight: 600, color: result.status === 'DONE' ? '#14532d' : '#991b1b' }}>
            {result.status} · {result.decision ?? '-'}{result.reason ? ` · ${result.reason}` : ''}
            {result.qtype ? ` · ${result.qtype} (서브에이전트 ${result.subagents?.length ?? 0})` : ''}
          </p>
          {synthetic && (
            <p id="agent-material-notice" role="note" style={{ background: '#fef3c7', padding: '0.5rem', fontWeight: 600 }}>
              합성 교육 자료를 근거로 한 답변입니다. 실제 법령이나 산업안전 기준이 아닙니다.
            </p>
          )}
          {unclassified && (
            <p role="note" style={{ background: '#e0e7ff', padding: '0.5rem' }}>분류되지 않은 자료가 포함되어 있습니다. 실제 기준으로 간주하지 마십시오.</p>
          )}
          {result.answer && <p id="agent-answer" style={{ whiteSpace: 'pre-wrap' }}>{result.answer}</p>}
          {(result.unanswered ?? []).length > 0 && <p>근거가 없어 답하지 못한 부분: {result.unanswered.join(', ')}</p>}
          <details><summary>근거·검증·사용량</summary>
            <pre id="agent-body" style={{ whiteSpace: 'pre-wrap', fontSize: 12 }}>
              {JSON.stringify({ sources: result.sources, verification: result.verification, usage: result.usage,
                                subagents: result.subagents, context: result.context }, null, 2)}
            </pre>
          </details>
        </div>
      )}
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
    setBusy(true);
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
        <textarea id="rag-question" rows={4} placeholder="예: 작업 현장에서 안전모 착용 기준은 무엇인가요?" required maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)} />
        <label className="mode-control"><input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} /><span>LIVE (승인된 환경만)<small>{live?'실제 모델 요청':'MOCK · 실습 모드'}</small></span></label>
        {live && <div><label className="field-label" htmlFor="rag-token">PoC 인증 토큰</label><input id="rag-token" type="password" autoComplete="off" placeholder="PoC token" value={token} onChange={(e) => setToken(e.target.value)} /></div>}
        <div className="actions"><button className="primary" disabled={busy}>{busy ? '실행 중' : '질문'}</button></div>
      </form>
      <div className="result-pane" aria-busy={busy}><h3>답변 및 근거</h3>
      {busy && <p className="working" role="status">질문을 처리하고 있습니다…</p>}
      {!result && !busy && <EmptyResult>질문을 실행하면 답변 및 근거를 확인할 수 있습니다.</EmptyResult>}
      {result && (
        <section>
          <p id="status" role="status" data-kind={result.kind} data-http-status={result.status ?? ''}
             style={{ fontWeight: 600, color: result.ok ? '#14532d' : '#991b1b' }}>
            {statusLine(result)}
            {result.traceId ? ` · trace_id=${result.traceId}` : ''}
          </p>
          {(result.body?.materials ?? []).filter((m) => m.material === 'synthetic').length > 0 && (
            <p id="material-notice" role="note" style={{ background: '#fef3c7', padding: '0.5rem', fontWeight: 600 }}>
              합성 교육 자료를 근거로 한 답변입니다. 실제 법령이나 산업안전 기준이 아닙니다.
              {[...new Set(result.body.materials.filter((m) => m.notice).map((m) => m.notice))].map((n) => (
                <span key={n} style={{ display: 'block', fontWeight: 400 }}>문서 고지: {n}</span>
              ))}
            </p>
          )}
          {typeof result.body?.answer==='string' && <div className="answer-block"><span className="eyebrow">ANSWER</span><p>{result.body.answer}</p>{Array.isArray(result.body.sources) && <span className="field-hint">출처 {result.body.sources.length}개</span>}</div>}
          {result.body !== null && <details open><summary>근거 · 원본 API 응답</summary><pre id="body">{JSON.stringify(result.body, null, 2)}</pre></details>}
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

