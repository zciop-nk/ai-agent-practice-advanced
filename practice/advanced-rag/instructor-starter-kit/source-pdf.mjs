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
