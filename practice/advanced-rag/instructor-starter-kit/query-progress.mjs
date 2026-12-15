// 진행 단계만 표시한다. 검증된 최종 결과가 없으면 실패로 처리한다.
const stages=["accepted","routed","retrieved","answer_ready","answer_validated"];
export function progressParser(onStage,expectedMode){
 let buffer="",terminal=null,stage=-1;
 return {
  push(chunk){
   buffer+=chunk;
   if(buffer.length>1024*1024)throw Error("STREAM_TOO_LARGE");
   let i;
   while((i=buffer.indexOf("\n\n"))>=0){
    const block=buffer.slice(0,i);buffer=buffer.slice(i+2);
    if(!block.trim())continue;
    if(terminal)throw Error("EXTRA_EVENT");
    const lines=block.split("\n");
    const name=lines.find(x=>x.startsWith("event: "))?.slice(7);
    const data=JSON.parse(lines.filter(x=>x.startsWith("data: ")).map(x=>x.slice(6)).join("\n"));
    if(name==="progress"){
     const next=stages.indexOf(data.stage);
     if(next<0||next<=stage)throw Error("INVALID_STAGE");
     stage=next;onStage(data.stage);
    }else if(name==="result"){
     if(!data||!["MOCK","LIVE"].includes(data.mode)||typeof data.answer!=="string"||!Array.isArray(data.sources)||!data.usage)throw Error("INVALID_RESULT");
     if(expectedMode&&data.mode!==expectedMode)throw Error("MODE_MISMATCH");
     if(data.answer_status!=null&&!["ANSWER","PARTIAL","ABSTAIN"].includes(data.answer_status))throw Error("INVALID_STATUS");
     if(data.usage.truncated===true||!data.answer.trim())throw Error("INCOMPLETE_ANSWER");
     if(stage===4&&data.verification_status!=="PASSED")throw Error("VERIFICATION_MISMATCH");
     if(data.verification_status==="REJECTED"&&(data.answer_status!=="ABSTAIN"||data.cited_source_ids?.length))throw Error("VERIFICATION_MISMATCH");
     terminal={kind:"json",status:200,ok:true,body:data};
    }else if(name==="error"){
     const trace=typeof data.trace_id==="string"&&/^[a-f0-9]{32}$/.test(data.trace_id)?data.trace_id:null;
     terminal={kind:"json",status:503,ok:false,traceId:trace,body:{detail:data.code==="QUERY_TIMEOUT"?"서버 처리 시간이 한도를 넘었어요. 자동 재요청하지 않았어요.":"서버 처리 중 오류가 발생했어요."}};
    }else throw Error("INVALID_EVENT");
   }
  },
  finish(){
   if(buffer.trim()||!terminal)throw Error("INCOMPLETE_STREAM");
   return terminal;
  }
 };
}
export async function streamQuery(question,live,token,signal,onStage,previous=null){
 let reader;
 try{
  const res=await fetch("/api/query/stream",{method:"POST",signal,headers:{"Content-Type":"application/json",...(live?{Authorization:"Bearer "+token}:{})},body:JSON.stringify({question,live,...(previous?{previous_question:previous}:{})})});
  if(!res.ok)return {kind:"json",status:res.status,ok:false,body:{detail:"스트리밍 요청을 실행하지 못했어요."}};
  if(!res.body||!res.headers.get("content-type")?.includes("text/event-stream"))return {kind:"protocol",status:res.status,ok:false,body:null};
  reader=res.body.getReader();
  const decoder=new TextDecoder(),parser=progressParser(onStage,live?"LIVE":"MOCK");
  for(;;){
   const {value,done}=await reader.read();
   if(done)break;
   try{parser.push(decoder.decode(value,{stream:true}));}catch{return {kind:"protocol",status:res.status,ok:false,body:null};}
  }
  try{parser.push(decoder.decode());return parser.finish();}
  catch{return {kind:"protocol",status:res.status,ok:false,body:null};}
 }catch{
  return {kind:"network",status:null,ok:false,body:null};
 }finally{
  if(reader){try{await reader.cancel()}catch{}reader.releaseLock()}
 }
}
