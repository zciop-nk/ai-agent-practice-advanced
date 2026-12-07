import React, { useState } from 'react';

export default function CrudPanel() {

  const [token, setToken] = useState('');
  const [content, setContent] = useState('');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  async function submit(e) {

    e.preventDefault();

    if (!token.trim() || !content.trim() || busy) return;

    setBusy(true);
    setResult(null);

    try {

      const response = await fetch('/api/crud', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer ' + token
        },
        body: JSON.stringify({
          content: content
        })
      });

      const body = await response.json().catch(() => null);

      setResult({
        ok: response.ok,
        status: response.status,
        body: body
      });

      if (response.status === 201) {
        setContent('');
      }

    } catch {

      setResult({
        ok: false,
        status: null,
        body: {
          detail: 'Network connection failed'
        }
      });

    } finally {

      setBusy(false);

    }
  }

  return (
    <section id="database" className="lab-panel">
      <header className="panel-heading"><span className="module-icon"><svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 4 16 4 16 0V5M4 12v7c0 4 16 4 16 0v-7"/></svg></span><div><h2>Supabase INSERT Test</h2><p>개인 데이터베이스 스키마에 실습 데이터를 등록합니다.</p></div></header>
      <div className="panel-body">
      <form className="task-form" onSubmit={submit} aria-busy={busy}>
        <label className="field-label" htmlFor="crud-token">CRUD API Token</label>

        <input
          id="crud-token"
          type="password"
          autoComplete="off"
          required
          placeholder="Enter your CRUD token"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          style={{
            width: '100%',
            padding: 8,
            boxSizing: 'border-box'
          }}
        />

        <label className="field-label" htmlFor="crud-content">Content <small>{content.length} / 1000</small></label>

        <textarea
          id="crud-content"
          required
          maxLength={1000}
          rows={4}
          placeholder="Enter test data"
          value={content}
          onChange={(e) => setContent(e.target.value)}
          style={{
            width: '100%',
            boxSizing: 'border-box'
          }}
        />

        <div className="actions"><button className="primary" disabled={busy || !token.trim() || !content.trim()}>{busy ? 'Processing...' : 'INSERT'}</button></div>

      </form>

      <div className="result-pane" aria-busy={busy}><h3>등록 결과</h3>
      {busy && <p className="working" role="status">데이터를 등록하고 있습니다…</p>}
      {!result && !busy && <div className="empty-result"><span className="empty-symbol" aria-hidden="true">↳</span><div><strong>아직 등록 결과가 없습니다</strong><p>인증 토큰과 테스트 데이터를 입력하세요.</p></div></div>}
      {result && (
        <section>

          <p
            role="status"
            style={{
              fontWeight: 600,
              color: result.ok ? '#14532d' : '#991b1b'
            }}
          >
            {result.ok ? 'INSERT PASS' : 'INSERT FAIL'}
            {' - HTTP '}
            {result.status ?? 'Network Error'}
          </p>

          {result.status===201 && result.body && <dl className="record-summary"><dt>등록 ID</dt><dd>{result.body.id}</dd><dt>등록 내용</dt><dd>{result.body.content}</dd></dl>}
          <details open><summary>원본 API 응답</summary><pre style={{
            whiteSpace: 'pre-wrap',
            background: '#f5f5f5',
            padding: 12
          }}>
            {JSON.stringify(result.body, null, 2)}
          </pre></details>

        </section>
      )}

      </div></div>
    </section>
  );
}
