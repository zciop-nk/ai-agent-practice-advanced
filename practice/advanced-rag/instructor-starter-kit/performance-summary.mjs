// Measurement only; no claim of semantic accuracy or provider billing.
export const BASELINE=Object.freeze({tokens:2921,ms:13029.62,target:800});
const integer=x=>Number.isSafeInteger(x)&&x>=0;
const finite=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0;
export function usageSummary(body){
 if(body?.mode!=='LIVE')return null;
 const u=body.usage||{},calls=u.llm_calls;
 const pair=[u.input_tokens,u.output_tokens],planner=[u.planner_input_tokens,u.planner_output_tokens];
 let total=null;
 if(integer(calls)&&calls>0&&pair.every(integer)){
   if(planner.every(integer)&&(calls>1||planner.every(x=>x===0)))total=pair[0]+pair[1]+planner[0]+planner[1];
   else if(calls<=1&&planner.every(x=>x==null))total=pair[0]+pair[1];
 }
 if(calls===0&&u.answer_cache_hit!==true&&[...pair,...planner].every(x=>x==null||x===0))total=0;
 if(!integer(total))total=null;
 const reasoning=integer(u.reasoning_tokens)&&integer(u.output_tokens)&&u.reasoning_tokens<=u.output_tokens?u.reasoning_tokens:null;
 return {total,input:integer(u.input_tokens)?u.input_tokens:null,output:integer(u.output_tokens)?u.output_tokens:null,
   reasoning,planner:planner.every(integer)?planner[0]+planner[1]:null,
   ms:finite(u.elapsed_ms)?u.elapsed_ms:null,cache:u.answer_cache_hit===true,
   budgetHeld:u.answer_policy?.chat_budget?.status==="ESTIMATE_EXCEEDS",
   noGeneration:calls===0&&u.answer_cache_hit!==true,
   under:total===null||calls===0||u.answer_policy?.chat_budget?.status==="ESTIMATE_EXCEEDS"||u.answer_cache_hit===true?null:total<=BASELINE.target,
   cap:integer(u.max_output_tokens)?u.max_output_tokens:null};
}
export function readComparison(raw){
 if(!raw||raw.promotion_allowed!==false||raw.historical_comparison_status!=='NOT_COMPARABLE'
    ||!['COMPARABLE','HOLD'].includes(raw.comparison_status))throw Error('invalid report');
 const t=raw.total_token_target;
 if(!t||t.limit_chat_tokens!==800||!integer(t.requests)||t.requests===0||
    !integer(t.quality_and_budget_pass)||t.quality_and_budget_pass>t.requests||
    !['PASS','FAIL','HOLD'].includes(t.status))throw Error('invalid target');
 if((raw.comparison_status==='HOLD')!==(t.status==='HOLD')||
    (t.status==='PASS'&&t.quality_and_budget_pass!==t.requests)||
    (t.status==='FAIL'&&t.quality_and_budget_pass===t.requests))throw Error('inconsistent target');
 const summarize=g=>{
   if(g==null)return null;
   if(!integer(g.requests)||g.requests===0)throw Error('invalid group');
   const sides={};
   for(const key of ['baseline','candidate']){
     const s=g[key];
     if(!s||!integer(s.correct)||s.correct>g.requests)throw Error('invalid accuracy');
     if(raw.comparison_status==='COMPARABLE'&&s.correct!==g.requests)throw Error('quality failure');
     const value=k=>{
       const m=s[k]?.median;
       if(m==null&&raw.comparison_status==='HOLD')return null;
       if(!finite(m))throw Error('invalid metric');
       return m;
     };
     sides[key]={correct:s.correct,tokens:value('chat_tokens'),ms:value('server_ms')};
   }
   return {requests:g.requests,...sides};
 };
 const positive=summarize(raw.positive),abstain=summarize(raw.abstain);
 if((positive?.requests||0)+(abstain?.requests||0)!==t.requests||
    (raw.comparison_status==='COMPARABLE'&&(!positive||!abstain)))throw Error('invalid count');
 return {status:raw.comparison_status,target:t.status,passed:t.quality_and_budget_pass,
    requests:t.requests,positive,abstain};
}
