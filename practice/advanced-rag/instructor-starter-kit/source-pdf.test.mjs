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

test("review requires original identity and matched source excerpt",async()=>{
 const {validateReview}=await import("./source-pdf.mjs");
 const hash="a".repeat(64),sources=[{id:hash+":1:0",page:1,source_excerpt:"검토 근거 문구"}];
 const p={page:1,width:100,height:100,png_base64:"iVBORw0KGgo=",marks:[{excerpt:"근거 문구",rect:[1,2,20,30]}]};
 const report={schema:"pdf-review-v1",original_sha256:hash,pages:[p]};
 assert.equal(validateReview(report,hash,sources).length,1);
 assert.throws(()=>validateReview(report,"b".repeat(64),sources),/REVIEW_IDENTITY/);
 assert.throws(()=>validateReview(report,hash,[{...sources[0],source_excerpt:"다른 문구"}]),/NO_MATCHED_LOCATION/);
});
