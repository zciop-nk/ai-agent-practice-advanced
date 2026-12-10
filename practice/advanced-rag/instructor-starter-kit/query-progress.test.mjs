
import {test} from "node:test";
import assert from "node:assert/strict";
import {progressParser} from "./query-progress.mjs";
const e=(name,data)=>"event: "+name+"\ndata: "+JSON.stringify(data)+"\n\n";
test("split progress and final result",()=>{
 const stages=[],p=progressParser(s=>stages.push(s));
 const all=e("progress",{stage:"accepted"})+e("progress",{stage:"retrieved"})+e("result",{mode:"MOCK",answer:"ok",sources:[],usage:{}});
 for(let i=0;i<all.length;i+=7)p.push(all.slice(i,i+7));
 assert.deepEqual(stages,["accepted","retrieved"]);
 assert.equal(p.finish().body.answer,"ok");
});
test("incomplete, duplicate terminal and invalid stage fail closed",()=>{
 const p=progressParser(()=>{});p.push(e("progress",{stage:"accepted"}));
 assert.throws(()=>p.finish(),/INCOMPLETE/);
 assert.throws(()=>p.push(e("progress",{stage:"accepted"})),/INVALID_STAGE/);
 const q=progressParser(()=>{});q.push(e("error",{trace_id:"secret"}));
 assert.equal(q.finish().traceId,null);
 assert.throws(()=>q.push(e("error",{})),/EXTRA_EVENT/);
});
