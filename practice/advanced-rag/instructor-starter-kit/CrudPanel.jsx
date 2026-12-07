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
  const deleteDialog=useRef(null);
  const listButton=useRef(null);
  const restoreFocus=useRef(null);
  useEffect(()=>{
    if(remove){if(!deleteDialog.current?.open)deleteDialog.current?.showModal();deleteCancel.current?.focus();}
  },[remove]);
  useEffect(()=>{if(!busy&&!remove&&restoreFocus.current){restoreFocus.current.focus();restoreFocus.current=null;}},[busy,remove]);
  useEffect(()=>{if(edit!==null&&!busy)input.current?.focus();},[edit,busy]);
  function dismissDelete(){if(busy)return;deleteDialog.current?.close();restoreFocus.current=deleteTrigger.current;setRemove(null);}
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
      if(r.ok){deleteDialog.current?.close();restoreFocus.current=listButton.current;setRemove(null);if(edit===target.id)cancelEdit();await load();}else{setRemove(current=>current?{...current,error:r.status===403?'인증을 확인한 뒤 다시 시도하세요.':'삭제하지 못했습니다. 다시 시도하세요.'}:current);}
    });
  }
  return <section id="database" className="lab-panel">
    <header className="panel-heading"><span className="module-icon"><svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 4 16 4 16 0V5M4 12v7c0 4 16 4 16 0v-7"/></svg></span><div><h2>데이터 등록 및 수정</h2><p>인증 후 새 레코드를 추가하거나 기존 내용을 변경하세요.</p></div></header>
    <div className="panel-body">
      <form className="task-form" onSubmit={submit} aria-busy={busy}>
        <label className="field-label" htmlFor="crud-token">CRUD 인증 토큰</label>
        <input id="crud-token" type="password" autoComplete="off" required disabled={busy} placeholder="인증 토큰을 입력하세요." value={token} onChange={changeToken}/>
        <p className="field-hint">토큰은 브라우저 메모리에만 유지됩니다.</p>
        <label className="field-label" htmlFor="crud-content">{edit===null?'등록할 내용':'수정할 내용 · ID '+edit}<small>{content.length} / 1000</small></label>
        <textarea ref={input} id="crud-content" required maxLength={1000} rows={4} disabled={busy} placeholder="내용을 입력하세요." value={content} onChange={e=>setContent(e.target.value)}/>
        <div className="actions"><button className="primary" disabled={busy||!ready||!content.trim()}>{busy?'처리 중…':edit===null?'데이터 등록':'변경사항 저장'}</button>{edit!==null&&<button type="button" disabled={busy} onClick={cancelEdit}>수정 취소</button>}</div>
        {result&&<div className="crud-response">
          <p role="status" data-tone={result.ok?'success':'error'}>{({INSERT:'등록',UPDATE:'수정',DELETE:'삭제',READ:'조회'})[result.operation]} {result.ok?'완료':'실패'} · HTTP {result.status??'응답 없음'}</p>
          {result.ok&&result.body?.id!=null&&<dl className="record-summary"><dt>레코드 ID</dt><dd>{result.body.id}</dd>{typeof result.body.content==='string'&&<><dt>내용</dt><dd>{result.body.content}</dd></>}</dl>}
          {!result.ok&&<p className="error-explanation">{result.status===403?'인증 토큰과 CRUD 활성화 설정을 확인하세요.':result.status===404?'해당 레코드가 존재하지 않습니다.':'요청 결과를 확인한 뒤 다시 시도하세요.'}</p>}
          <details><summary>원본 API 응답</summary><pre>{JSON.stringify(result.body,null,2)}</pre></details>
        </div>}
      </form>
      <div className="result-pane" aria-busy={busy}>
        <div className="crud-list-head"><h3>데이터 조회</h3><button ref={listButton} type="button" disabled={busy||!ready} onClick={()=>guarded(()=>load())}>{items?'새로고침':'데이터 조회'}</button></div>
        {busy&&<p className="working" role="status">요청을 처리하고 있습니다…</p>}
        {listError&&<p role="alert">조회 실패 · HTTP {listError.status??'Network Error'} · {typeof listError.body?.detail==='string'?listError.body.detail:'응답을 확인하세요.'}</p>}
        {!items&&!busy&&!listError&&<div className="empty-result"><div><strong>아직 조회하지 않았습니다</strong><p>토큰을 입력하고 조회를 누르세요.</p></div></div>}
        {items?.length===0&&<div className="empty-result"><strong>등록된 데이터가 없습니다</strong></div>}
        {items?.length>0&&<div className="crud-rows">{items.map(row=><article className="crud-row" key={row.id}><div className="crud-row-main"><div className="crud-row-meta"><strong>#{row.id}</strong><time dateTime={row.created_at}>{row.created_at?new Date(row.created_at).toLocaleString('ko-KR'):''}</time></div><p>{row.content}</p></div><div className="actions"><button type="button" disabled={busy} onClick={()=>chooseEdit(row.id)}>수정</button><button type="button" className="danger-outline" disabled={busy} onClick={e=>{deleteTrigger.current=e.currentTarget;setRemove(row);}}>삭제</button></div></article>)}</div>}
        {cursor!==null&&<button type="button" disabled={busy} onClick={()=>guarded(()=>load(cursor))}>이전 데이터 30개</button>}
        {remove&&<dialog ref={deleteDialog} className="delete-confirm" aria-labelledby="delete-heading" aria-describedby="delete-description" onCancel={e=>{e.preventDefault();dismissDelete();}}><div className="delete-header"><span className="delete-icon" aria-hidden="true"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7"/></svg></span><div><h3 id="delete-heading">데이터를 삭제할까요?</h3><p id="delete-description">삭제한 데이터는 복구할 수 없습니다.</p></div></div><div className="delete-preview"><span>레코드 #{remove.id}</span><p>{remove.content}</p></div>{remove.error&&<p role="alert" className="error-explanation">{remove.error}</p>}<div className="actions"><button type="button" ref={deleteCancel} disabled={busy} onClick={dismissDelete}>취소</button><button type="button" className="danger" disabled={busy} onClick={confirmDelete}>{busy?'삭제 중…':'삭제 확인'}</button></div></dialog>}
      </div>
    </div>
  </section>;
}
