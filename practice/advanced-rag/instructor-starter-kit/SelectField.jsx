import React,{useState,useRef,useLayoutEffect,useEffect} from 'react';
import {createPortal} from 'react-dom';

/** Select-only combobox. All popup states use our own design tokens, not OS option rendering. */
export default function SelectField({id,label,value,options,onChange,disabled=false}){
 const root=useRef(null),trigger=useRef(null),popup=useRef(null),typing=useRef({text:'',time:0});
 const [open,setOpen]=useState(false),[active,setActive]=useState(-1),[position,setPosition]=useState(null);
 const chosen=options.findIndex(o=>o.value===value);
 const enabled=options.map((o,i)=>o.disabled?-1:i).filter(i=>i>=0);
 const visible=open&&!disabled&&enabled.length>0;
 function show(index=chosen){if(disabled||!enabled.length)return;setActive(enabled.includes(index)?index:enabled[0]);setOpen(true)}
 function close(){setOpen(false);setPosition(null);typing.current={text:'',time:0}}
 function pick(index){const o=options[index];if(!o||o.disabled)return;onChange(o.value);close();trigger.current?.focus({preventScroll:true})}
 function move(delta){const i=enabled.indexOf(active);setActive(enabled[Math.max(0,Math.min(enabled.length-1,i<0?0:i+delta))])}
 function key(e){
  if(disabled)return;
  switch(e.key){
   case 'ArrowDown':case 'ArrowUp':e.preventDefault();if(visible)move(e.key==='ArrowDown'?1:-1);else show(chosen>=0?chosen:(e.key==='ArrowDown'?enabled[0]:enabled.at(-1)));return;
   case 'Home':case 'End':e.preventDefault();if(!visible)show(e.key==='Home'?enabled[0]:enabled.at(-1));else setActive(e.key==='Home'?enabled[0]:enabled.at(-1));return;
   case 'Enter':case ' ':e.preventDefault();if(visible)pick(active);else show();return;
   case 'Escape':if(visible){e.preventDefault();e.stopPropagation();close()}return;
   case 'Tab':close();return;
   default:
    if(e.key.length!==1||e.ctrlKey||e.metaKey||e.altKey||e.isComposing)return;
    const now=Date.now(),text=(now-typing.current.time<700?typing.current.text:'')+e.key.toLocaleLowerCase();
    typing.current={text,time:now};
    const match=enabled.find(i=>options[i].label.toLocaleLowerCase().startsWith(text));
    if(match!==undefined){e.preventDefault();if(!visible)show(match);else setActive(match)}
  }
 }
 useLayoutEffect(()=>{
  if(!visible)return;
  const place=()=>{
   const r=trigger.current?.getBoundingClientRect();if(!r)return;
   const gap=6,margin=12,header=document.querySelector('.site-header')?.getBoundingClientRect().bottom||0;
   const below=window.innerHeight-r.bottom-gap-margin;
   const above=r.top-Math.max(margin,header)-gap;
   const flip=below<Math.min(options.length*44+10,240)&&above>below;
   const height=Math.max(48,Math.min(280,flip?above:below));
   const width=Math.min(r.width,window.innerWidth-2*margin);
   setPosition({left:Math.max(margin,Math.min(r.left,window.innerWidth-margin-width)),width,maxHeight:height,
    ...(flip?{bottom:window.innerHeight-r.top+gap}:{top:r.bottom+gap})});
  };
  place();
  const onScroll=e=>{if(popup.current?.contains(e.target))return;place()};
  window.addEventListener('resize',place);window.addEventListener('scroll',onScroll,true);
  return()=>{window.removeEventListener('resize',place);window.removeEventListener('scroll',onScroll,true)};
 },[visible,options.length]);
 useEffect(()=>{
  if(!visible)return;
  const outside=e=>{if(!root.current?.contains(e.target)&&!popup.current?.contains(e.target))close()};
  document.addEventListener('pointerdown',outside);
  return()=>document.removeEventListener('pointerdown',outside);
 },[visible]);
 useEffect(()=>{
  if(visible&&position)popup.current?.querySelector('[data-active=true]')?.scrollIntoView({block:'nearest',inline:'nearest'});
 },[visible,active,position?.top,position?.bottom]);
 useEffect(()=>{if(disabled||!enabled.length)close()},[disabled,options.length]);
 return <div className="select-field" ref={root}>
  <label id={id+'-label'} className="field-label" htmlFor={id}>{label}</label>
  <button ref={trigger} type="button" role="combobox" id={id} className="select-trigger" aria-labelledby={id+'-label'} aria-expanded={visible} aria-haspopup="listbox" aria-controls={visible?id+'-list':undefined} aria-activedescendant={visible&&active>=0?id+'-option-'+active:undefined} disabled={disabled||!enabled.length} onClick={()=>visible?close():show()} onKeyDown={key} onBlur={close}>
   <span className="select-value">{options[chosen]?.label||'선택하세요'}</span>
   <svg aria-hidden="true" className="select-chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="m6 9 6 6 6-6"/></svg>
  </button>
  {visible&&position&&createPortal(<div ref={popup} className="select-popup" role="listbox" id={id+'-list'} aria-labelledby={id+'-label'} style={position}>
   {options.map((o,i)=><div key={o.value} id={id+'-option-'+i} role="option" aria-selected={i===chosen} aria-disabled={o.disabled||undefined} data-active={i===active} className="select-option" onPointerMove={()=>{if(!o.disabled)setActive(i)}} onMouseDown={e=>e.preventDefault()} onClick={()=>pick(i)}>
    <span>{o.label}</span><svg aria-hidden="true" className="select-check" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m5 12 4 4L19 6"/></svg>
   </div>)}
  </div>,document.body)}
 </div>
}
