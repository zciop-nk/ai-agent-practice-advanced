import test from "node:test";
import assert from "node:assert/strict";
import {prepareCitations, citationPlugin} from "../answer-citations.mjs";
const id = "a".repeat(64)+":1:0";
const sources = [{id},{id:"b".repeat(64)+":2:0"}];
test("exact citations and unknown or abbreviated IDs",()=>{
  assert.deepEqual(prepareCitations(`[${id}]`,sources).markers,[[1]]);
  assert.deepEqual(prepareCitations(`[출처: ${id}]`,sources).markers,[[1]]);
  assert.deepEqual(prepareCitations(`[출처 ID: ${id}, ...:2:0]`,sources).markers,[[1,null]]);
  assert.deepEqual(prepareCitations(`[출처: ${id}]`,[]).markers,[[null]]);
});
test("markdown retained and generated anchor maps to exact source",()=>{
  const p=prepareCitations(`**Bold** [출처: ${id}]`,sources);
  assert.ok(p.markdown.startsWith("**Bold**"));
  const tree={children:[{type:"text",value:p.markdown}]};
  citationPlugin(p,"rag")()(tree);
  assert.equal(tree.children[1].url,"#rag-source-1");
  assert.equal(tree.children[1].children[0].value,"[1]");
});
test("duplicate IDs map once",()=>{
  assert.deepEqual(prepareCitations(`[출처: ${id},${id}]`,sources).markers,[[1]]);
});
