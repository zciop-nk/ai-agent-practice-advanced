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
  const [filter,setFilter]=useState('');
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
    if(r.ok && Array.isArray(r.body?.items)){setItems(prev=>before===null?r.body.items:[...(prev||[]),...r.body.items.filter(x=>!(prev||[]).some(y=>y.id===x.id))]);setCursor(r.body.next_before_id??null);}
    else{setListError(r);if(before===null){setItems(null);setCursor(null);}}
    return r;
  }
  function changeToken(e) {
    setToken(e.target.value);setItems(null);setCursor(null);setEdit(null);setRemove(null);setContent('');setResult(null);setListError(null);setFilter('');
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
  const visibleItems=(items||[]).filter(row=>!filter.trim()||String(row.id).includes(filter.trim())||String(row.content||'').toLocaleLowerCase().includes(filter.trim().toLocaleLowerCase()));
  return <section id="database" className="lab-panel">
    <div className="panel-body split-workspace">
      <form className="task-form" onSubmit={submit} aria-busy={busy}>
        <header className="pane-heading"><h2>{edit===null?'데이터 등록':'데이터 수정'}</h2></header>
        <label className="field-label" htmlFor="crud-token">CRUD 인증 토큰</label>
        <input id="crud-token" type="password" autoComplete="off" required disabled={busy} placeholder="인증 토큰을 입력하세요." value={token} onChange={changeToken}/>
        <p className="field-hint">토큰은 브라우저 메모리에만 유지됩니다.</p>
        <label className="field-label" htmlFor="crud-content">{edit===null?'등록할 내용':'수정할 내용 · ID '+edit}<small>{content.length} / 1000</small></label>
        <textarea ref={input} id="crud-content" required maxLength={1000} rows={4} disabled={busy} placeholder="내용을 입력하세요." value={content} onChange={e=>setContent(e.target.value)}/>
        <div className="actions"><button className="primary" disabled={busy||!ready||!content.trim()}>{busy?'처리 중…':edit===null?'데이터 등록':'변경사항 저장'}</button>{edit!==null&&<button type="button" disabled={busy} onClick={cancelEdit}>수정 취소</button>}</div>

      </form>
      <div className="result-pane" data-empty={!items&&!busy&&!listError&&!result} aria-busy={busy}>
        <header className="pane-heading crud-list-head"><div><h3>데이터 조회</h3>{items&&<p>불러온 데이터 {items.length}건{cursor!==null?' · 추가 데이터 있음':''}</p>}</div><button ref={listButton} type="button" disabled={busy||!ready} onClick={()=>guarded(()=>load())}>{items?'새로고침':'데이터 조회'}</button></header>
        {busy&&<p className="working" role="status">요청을 처리하고 있습니다…</p>}
        {result&&<div className="crud-response">
          <p role="status" data-tone={result.ok?'success':'error'}>{({INSERT:'등록',UPDATE:'수정',DELETE:'삭제',READ:'조회'})[result.operation]} {result.ok?'완료':'실패'}<span className="http-label">{result.operation}</span></p>
          {result.ok&&result.body?.id!=null&&<dl className="record-summary"><dt>레코드 ID</dt><dd>{result.body.id}</dd></dl>}
          {!result.ok&&<p className="error-explanation">{result.status===403?'인증 토큰과 CRUD 활성화 설정을 확인하세요.':result.status===404?'해당 레코드가 존재하지 않습니다.':'요청 결과를 확인한 뒤 다시 시도하세요.'}</p>}
          <details><summary>실행 상세 · 원본 API 응답</summary><div className="detail-inner"><p className="field-hint">HTTP {result.status??'응답 없음'} · {result.operation}</p><pre>{JSON.stringify(result.body,null,2)}</pre></div></details>
        </div>}
        {listError&&<div className="crud-response"><p role="alert">데이터를 조회하지 못했어요.</p><p className="error-explanation">{listError.status===403||listError.status===401?'CRUD 인증 토큰과 기능 활성화 설정을 확인하세요.':listError.status==null?'서버 연결을 확인하고 다시 조회하세요.':'잠시 후 다시 조회하거나 실행 상세를 확인하세요.'}</p><details><summary>조회 상세 · 원본 API 응답</summary><div className="detail-inner"><p className="field-hint">HTTP {listError.status??'응답 없음'}</p><pre>{JSON.stringify(listError.body,null,2)}</pre></div></details></div>}
        {!items&&!busy&&!listError&&<div className="empty-result"><div><strong>{ready?'등록된 데이터를 조회해 보세요':'CRUD 인증 토큰을 입력하세요'}</strong><p>{ready?'데이터 조회를 누르면 등록된 레코드를 확인할 수 있어요.':'토큰을 입력하면 데이터 조회와 등록을 할 수 있어요.'}</p></div></div>}
        {items?.length===0&&<div className="empty-result"><div><strong>등록된 데이터가 없어요</strong><p>등록할 내용을 입력하고 데이터 등록을 눌러 보세요.</p></div></div>}
        {items?.length>0&&<div className="crud-filter"><label className="field-label" htmlFor="crud-filter">조회한 데이터 내 검색 <small>{visibleItems.length}/{items.length}건</small></label><input id="crud-filter" value={filter} onChange={e=>setFilter(e.target.value)} placeholder="ID 또는 내용 검색" disabled={busy}/>{filter&&<button type="button" disabled={busy} onClick={()=>setFilter('')}>검색어 지우기</button>}<p className="field-hint">현재 불러온 범위만 검색해요. 전체 목록을 확인하려면 데이터를 더 불러오세요.</p></div>}{items?.length>0&&visibleItems.length===0&&<p className="field-hint">현재 불러온 데이터에 일치하는 항목이 없어요.</p>}{visibleItems.length>0&&<div className="crud-rows">{visibleItems.map(row=><article className="crud-row" key={row.id}><div className="crud-row-main"><div className="crud-row-meta"><strong>#{row.id}</strong><time dateTime={row.created_at}>{row.created_at?new Date(row.created_at).toLocaleString('ko-KR'):''}</time></div><p>{row.content}</p></div><div className="actions"><button type="button" disabled={busy} onClick={()=>chooseEdit(row.id)}>수정</button><button type="button" className="danger-outline" disabled={busy} onClick={e=>{deleteTrigger.current=e.currentTarget;setRemove(row);}}>삭제</button></div></article>)}</div>}
        {cursor!==null&&<button type="button" disabled={busy} onClick={()=>guarded(()=>load(cursor))}>데이터 더 불러오기 (최대 30개)</button>}
        {remove&&<dialog ref={deleteDialog} className="delete-confirm" aria-labelledby="delete-heading" aria-describedby="delete-description" onCancel={e=>{e.preventDefault();dismissDelete();}}><div className="delete-header"><span className="delete-icon" aria-hidden="true"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7"/></svg></span><div><h3 id="delete-heading">데이터를 삭제할까요?</h3><p id="delete-description">삭제한 데이터는 복구할 수 없습니다.</p></div></div><div className="delete-preview"><span>레코드 #{remove.id}</span><p>{remove.content}</p></div>{remove.error&&<p role="alert" className="error-explanation">{remove.error}</p>}<div className="actions"><button type="button" ref={deleteCancel} disabled={busy} onClick={dismissDelete}>취소</button><button type="button" className="danger" disabled={busy} onClick={confirmDelete}>{busy?'삭제 중…':'삭제 확인'}</button></div></dialog>}
      </div>
    </div>
  </section>;
}
