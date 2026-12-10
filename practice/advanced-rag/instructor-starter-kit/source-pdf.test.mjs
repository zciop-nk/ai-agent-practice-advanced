import {test} from "node:test";
import assert from "node:assert/strict";
import {webcrypto,createHash} from "node:crypto";
import {sourceCandidates,matchingPages,pdfHash} from "./source-pdf.mjs";
const hash="a".repeat(64);
test("legacy ID and page must agree",()=>{
 const sources=[{id:hash+":2:0",page:2},{id:hash+":2:1",page:2},{id:hash+":3:0",page:2},{id:"fixture",page:1}];
 assert.equal(sourceCandidates(sources).length,2);
 assert.deepEqual(matchingPages(sources,hash).map(x=>x.page),[2]);
 assert.deepEqual(matchingPages(sources,"b".repeat(64)),[]);
});
test("byte digest and header are checked",async()=>{
 const bytes=Buffer.from("%PDF-1.4 fixture");
 assert.equal(await pdfHash(new Blob([bytes]),webcrypto.subtle),createHash("sha256").update(bytes).digest("hex"));
 await assert.rejects(()=>pdfHash(new Blob(["not a pdf"]),webcrypto.subtle),/INVALID_PDF/);
});
