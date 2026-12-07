import React, { useState, useRef, useEffect } from 'react';

async function request(token, path='', method='GET', content) {
  try {
    const response = await fetch('/api/crud'+path, {
      method, cache:'no-store',
      headers:{Authorization:'Bearer '+token, ...(content===undefined?{}:{'Content-Type':'application/json'})},
      ...(content===undefined?{}:{body:JSON.stringify({content})})
    });
    const body=await response.json().catch(()=>null);
    return {ok:response.ok,status:response.status,body};
  } catch {
    return {ok:false,status:null,body:{detail:'Network connection failed'}};
  }
}

export default function CrudPanel() {
  const [token,setToken]=useState('');
  const [content,setContent]=useState('');
  const [result,setResult]=useState(null);
  const [busy,setBusy]=useState(false);
  const [items,setItems]=useState(null);
  const [cursor,setCursor]=useState(null);
  const [edit,setEdit]=useState(null);
  const [remove,setRemove]=useState(null);
  const [listError,setListError]=useState(null);
  const lock=useRef(false);
  const input=useRef(null);
  const ready=!!token.trim();
  const deleteCancel=useRef(null);
  const deleteTrigger=useRef(null);
  useEffect(()=>{if(remove)deleteCancel.current?.focus();},[remove]);
  useEffect(()=>{if(edit!==null&&!busy)input.current?.focus();},[edit,busy]);
  function dismissDelete(){setRemove(null);deleteTrigger.current?.focus();}
  async function guarded(fn) {
    if(lock.current || !ready)return;
    lock.current=true;setBusy(true);
    try{await fn();}finally{lock.current=false;setBusy(false);}
  }
  async function load(before=null) {
    setListError(null);
    const r=await request(token,before===null?'?limit=30':'?limit=30&before_id='+encodeURIComponent(before));
    if(r.ok && Array.isArray(r.body?.items)){setItems(r.body.items);setCursor(r.body.next_before_id);}
    else{setListError(r);setItems(null);setCursor(null);}
    return r;
  }
  function changeToken(e) {
    setToken(e.target.value);setItems(null);setCursor(null);setEdit(null);setRemove(null);setContent('');setResult(null);setListError(null);
  }
  function cancelEdit(){setEdit(null);setContent('');}
  async function submit(e){
    e.preventDefault();
    if(!content.trim())return;
    await guarded(async()=>{
      const r=await request(token,edit===null?'':'/'+encodeURIComponent(edit),edit===null?'POST':'PATCH',content);
      setResult({...r,operation:edit===null?'INSERT':'UPDATE'});
      if(r.ok && (r.status===201||r.status===200)){cancelEdit();await load();}
    });
  }
  async function chooseEdit(id){
    await guarded(async()=>{
      const r=await request(token,'/'+encodeURIComponent(id));
      if(r.ok && typeof r.body?.content==='string'){setEdit(r.body.id);setContent(r.body.content);setRemove(null);input.current?.focus();}
      else setResult({...r,operation:'READ'});
    });
  }
  async function confirmDelete(){
    const target=remove;
    if(!target)return;
    await guarded(async()=>{
      const r=await request(token,'/'+encodeURIComponent(target.id),'DELETE');
      setResult({...r,operation:'DELETE'});
      if(r.ok){setRemove(null);if(edit===target.id)cancelEdit();await load();}
    });
  }
  return <section id="database" className="lab-panel">
    <header className="panel-heading"><span className="module-icon"><svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 4 16 4 16 0V5M4 12v7c0 4 16 4 16 0v-7"/></svg></span><div><h2>데이터 관리</h2><p>개인 스키마의 데이터를 등록·조회·수정·삭제합니다.</p></div></header>
    <div className="panel-body">
      <form className="task-form" onSubmit={submit} aria-busy={busy}>
        <label className="field-label" htmlFor="crud-token">CRUD 인증 토큰</label>
        <input id="crud-token" type="password" autoComplete="off" required disabled={busy} placeholder="인증 토큰을 입력하세요." value={token} onChange={changeToken}/>
        <p className="field-hint">토큰은 브라우저 메모리에만 유지됩니다.</p>
        <label className="field-label" htmlFor="crud-content">{edit===null?'등록할 내용':'수정할 내용 · ID '+edit}<small>{content.length} / 1000</small></label>
        <textarea ref={input} id="crud-content" required maxLength={1000} rows={4} disabled={busy} placeholder="내용을 입력하세요." value={content} onChange={e=>setContent(e.target.value)}/>
        <div className="actions"><button className="primary" disabled={busy||!ready||!content.trim()}>{busy?'처리 중…':edit===null?'데이터 등록':'변경사항 저장'}</button>{edit!==null&&<button type="button" disabled={busy} onClick={cancelEdit}>수정 취소</button>}</div>
        {result&&<div className="crud-response">
          <p role="status" style={{color:result.ok?'#14532d':'#991b1b'}}>{({INSERT:'등록',UPDATE:'수정',DELETE:'삭제',READ:'조회'})[result.operation]} {result.ok?'완료':'실패'} · HTTP {result.status??'응답 없음'}</p>
          {result.ok&&result.body?.id!=null&&<dl className="record-summary"><dt>레코드 ID</dt><dd>{result.body.id}</dd>{typeof result.body.content==='string'&&<><dt>내용</dt><dd>{result.body.content}</dd></>}</dl>}
          {!result.ok&&<p className="error-explanation">{result.status===403?'인증 토큰과 CRUD 활성화 설정을 확인하세요.':result.status===404?'해당 레코드가 존재하지 않습니다.':'요청 결과를 확인한 뒤 다시 시도하세요.'}</p>}
          <details><summary>원본 API 응답</summary><pre>{JSON.stringify(result.body,null,2)}</pre></details>
        </div>}
      </form>
      <div className="result-pane" aria-busy={busy}>
        <div className="crud-list-head"><h3>데이터 조회</h3><button type="button" disabled={busy||!ready} onClick={()=>guarded(()=>load())}>데이터 조회</button></div>
        {busy&&<p className="working" role="status">요청을 처리하고 있습니다…</p>}
        {listError&&<p role="alert">조회 실패 · HTTP {listError.status??'Network Error'} · {typeof listError.body?.detail==='string'?listError.body.detail:'응답을 확인하세요.'}</p>}
        {!items&&!busy&&!listError&&<div className="empty-result"><div><strong>아직 조회하지 않았습니다</strong><p>토큰을 입력하고 조회를 누르세요.</p></div></div>}
        {items?.length===0&&<div className="empty-result"><strong>등록된 데이터가 없습니다</strong></div>}
        {items?.length>0&&<div className="crud-rows">{items.map(row=><article className="crud-row" key={row.id}><div className="crud-row-meta"><strong>#{row.id}</strong><time>{row.created_at?new Date(row.created_at).toLocaleString('ko-KR'):''}</time></div><p>{row.content}</p><div className="actions"><button type="button" disabled={busy} onClick={()=>chooseEdit(row.id)}>수정</button><button type="button" className="danger-outline" disabled={busy} onClick={e=>{deleteTrigger.current=e.currentTarget;setRemove(row);}}>삭제</button></div></article>)}</div>}
        {cursor!==null&&<button type="button" disabled={busy} onClick={()=>guarded(()=>load(cursor))}>이전 데이터 30개</button>}
        {remove&&<section className="delete-confirm" aria-labelledby="delete-heading" onKeyDown={e=>{if(e.key==="Escape"&&!busy)dismissDelete();}}><h3 id="delete-heading">데이터 #{remove.id} 삭제</h3><p>{remove.content}</p><p>이 작업은 되돌릴 수 없습니다.</p><div className="actions"><button type="button" ref={deleteCancel} disabled={busy} onClick={dismissDelete}>취소</button><button type="button" className="danger" disabled={busy} onClick={confirmDelete}>삭제 확인</button></div></section>}
      </div>
    </div>
  </section>;
}
