import test from 'node:test';
import assert from 'node:assert/strict';
import {usageSummary,readComparison} from './performance-summary.mjs';
test('usage does not double count reasoning or equate missing usage with zero',()=>{
 assert.equal(usageSummary({mode:'MOCK'}),null);
 assert.equal(usageSummary({mode:'LIVE',usage:{llm_calls:1,input_tokens:500,output_tokens:300,reasoning_tokens:100}}).total,800);
 assert.equal(usageSummary({mode:'LIVE',usage:{llm_calls:2,input_tokens:500,output_tokens:300}}).total,null);
 assert.equal(usageSummary({mode:'LIVE',usage:{llm_calls:2,input_tokens:500,output_tokens:300,planner_input_tokens:30,planner_output_tokens:20}}).total,850);
 assert.equal(usageSummary({mode:'LIVE',usage:{llm_calls:0}}).total,0);
});
const group={requests:1,baseline:{correct:1,chat_tokens:{median:1000},server_ms:{median:3000}},candidate:{correct:1,chat_tokens:{median:700},server_ms:{median:2000}}};
const report={promotion_allowed:false,historical_comparison_status:'NOT_COMPARABLE',comparison_status:'COMPARABLE',positive:group,abstain:group,total_token_target:{limit_chat_tokens:800,requests:2,quality_and_budget_pass:2,status:'PASS'}};
test('validated local report only',()=>{
 assert.equal(readComparison(report).positive.candidate.tokens,700);
 assert.throws(()=>readComparison({...report,comparison_status:'HOLD'}));
 assert.throws(()=>readComparison({...report,total_token_target:{...report.total_token_target,quality_and_budget_pass:1}}));
 assert.throws(()=>readComparison({...report,positive:null}));
 assert.throws(()=>readComparison({...report,positive:{...group,candidate:{...group.candidate,correct:0}}}));
});

test('budget hold and cache cannot imply generation target success',()=>{
 const held=usageSummary({mode:'LIVE',usage:{llm_calls:0,answer_policy:{chat_budget:{status:'ESTIMATE_EXCEEDS'}}}});
 assert.equal(held.total,0);assert.equal(held.under,null);assert.equal(held.budgetHeld,true);
 assert.equal(usageSummary({mode:'LIVE',usage:{llm_calls:0,input_tokens:20,output_tokens:30}}).total,null);
 assert.equal(usageSummary({mode:'LIVE',usage:{llm_calls:1,input_tokens:20,output_tokens:30,planner_input_tokens:2,planner_output_tokens:3}}).total,null);
 assert.equal(usageSummary({mode:'LIVE',usage:{llm_calls:0,answer_cache_hit:true,input_tokens:0,output_tokens:0}}).under,null);
});

test('zero-call source lookup or abstention is not a generation budget success',()=>{
 const u=usageSummary({mode:'LIVE',usage:{llm_calls:0,input_tokens:0,output_tokens:0}});
 assert.equal(u.total,0);assert.equal(u.under,null);assert.equal(u.noGeneration,true);
});
