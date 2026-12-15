// Only legacy SHA-256 chunk IDs establish original-file identity.
export function sourceCandidates(sources) {
 return (Array.isArray(sources)?sources:[]).flatMap(s=>{
  const m=typeof s?.id==="string"?/^([a-f0-9]{64}):(\d+):(\d+)$/.exec(s.id):null;
  if(!m||!Number.isSafeInteger(s.page)||s.page<1||Number(m[2])!==s.page)return [];
  return [{id:s.id,hash:m[1],page:s.page,source:s.source||"원본 PDF"}];
 });
}
export function matchingPages(sources,hash) {
 return [...new Map(sourceCandidates(sources).filter(s=>s.hash===hash).map(s=>[s.page,s])).values()].sort((a,b)=>a.page-b.page);
}
export async function pdfHash(file,subtle=globalThis.crypto?.subtle) {
 if(!file||!Number.isFinite(file.size)||file.size<5||file.size>50*1024*1024||!subtle)throw Error("PDF_CHECK_UNAVAILABLE");
 const bytes=new Uint8Array(await file.arrayBuffer());
 if(String.fromCharCode(...bytes.slice(0,5))!=="%PDF-")throw Error("INVALID_PDF");
 const hash=await subtle.digest("SHA-256",bytes);
 return [...new Uint8Array(hash)].map(n=>n.toString(16).padStart(2,"0")).join("");
}

export function validateReview(report,hash,sources){
 if(report?.schema!=="pdf-review-v1"||report.original_sha256!==hash||!Array.isArray(report.pages)||report.pages.length>4)throw Error("REVIEW_IDENTITY");
 const norm=s=>String(s??"").replace(/\s+/g,"");
 const valid=sourceCandidates(sources).filter(s=>s.hash===hash);
 const out=[];
 for(const p of report.pages){
  if(!Number.isSafeInteger(p.page)||!valid.some(s=>s.page===p.page)||!Number.isSafeInteger(p.width)||!Number.isSafeInteger(p.height)||p.width<1||p.height<1||p.width*p.height>1500000)continue;
  if(typeof p.png_base64!=="string"||p.png_base64.length>8000000||!p.png_base64.startsWith("iVBORw0KGgo")||!/^[A-Za-z0-9+/]+={0,2}$/.test(p.png_base64)||!Array.isArray(p.marks)||p.marks.length>64)continue;
  const texts=sources.filter(s=>s.page===p.page&&valid.some(v=>v.id===s.id)).map(s=>norm(s.source_excerpt)).filter(Boolean);
  const marks=p.marks.filter(m=>typeof m.excerpt==="string"&&m.excerpt.length<=700&&norm(m.excerpt).length>0&&texts.some(t=>t.includes(norm(m.excerpt)))&&Array.isArray(m.rect)&&m.rect.length===4&&m.rect.every(Number.isSafeInteger)&&m.rect[0]>=0&&m.rect[1]>=0&&m.rect[0]<m.rect[2]&&m.rect[1]<m.rect[3]&&m.rect[2]<=p.width&&m.rect[3]<=p.height);
  if(marks.length)out.push({page:p.page,width:p.width,height:p.height,png_base64:p.png_base64,marks});
 }
 if(!out.length)throw Error("NO_MATCHED_LOCATION");
 return out;
}
