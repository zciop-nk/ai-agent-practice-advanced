"""기존 등록 청크의 부모 문맥 후보. 별도 DB 스키마나 가짜 인용 ID 없음."""
import re
ID=re.compile(r"([a-f0-9]{64}):([1-9]\d{0,6}):(\d{1,9})")

def adjacent_ids(row,step=800):
    m=ID.fullmatch(str(row.get("id","")))
    if not m or int(m[2])!=row.get("page"):return []
    offset=int(m[3])
    if offset%step:return []
    return [f"{m[1]}:{m[2]}:{o}" for o in (offset-step,offset+step) if o>=0]

def overlap(a,b,max_overlap=200):
    for n in range(min(max_overlap,len(a),len(b)),39,-1):
        if a[-n:]==b[:n]:return n
    return 0

def compatible(a,b,step=800,max_overlap=200):
    if b.get("id") not in adjacent_ids(a,step) or a.get("source")!=b.get("source") or a.get("page")!=b.get("page"):
        return False
    if any(a.get(k)!=b.get(k) for k in ("document_id","version","material","notice")):return False
    x,y=sorted((a,b),key=lambda r:int(r["id"].rsplit(":",1)[-1]))
    # IDs encode offsets in the original page. A repeated phrase alone is not proof of adjacency.
    n=verified_overlap(x,y,max_overlap)
    return bool(n)

def verified_overlap(x,y,max_overlap=200):
    left=int(x["id"].rsplit(":",1)[-1])
    right=int(y["id"].rsplit(":",1)[-1])
    n=len(x["content"])-(right-left)
    if not 40<=n<=min(max_overlap,len(y["content"])):return 0
    return n if x["content"][-n:]==y["content"][:n] else 0

def parent_manifest(rows,step=800,size=1000):
    by_id={r["id"]:r for r in rows}
    return {r["id"]:[i for i in adjacent_ids(r,step) if i in by_id and compatible(r,by_id[i],step,size-step)] for r in rows}

def expand(rows,neighbors,max_chars=12000,max_extra=2):
    if not 1<=max_extra<=2 or not 1<=max_chars<=24000:raise ValueError("invalid expansion budget")
    selected=list(rows);by_id={r["id"]:r for r in neighbors};seen={r["id"] for r in rows}
    remaining=max_chars-sum(len(r["content"]) for r in rows)
    added=0
    for row in rows:
        for cid in adjacent_ids(row):
            other=by_id.get(cid)
            if not other or cid in seen or not compatible(row,other) or len(other["content"])>remaining:continue
            selected.append({**other,"context_parent_of":row["id"],"similarity":None})
            seen.add(cid);remaining-=len(other["content"]);added+=1
            if added>=max_extra:return selected
    return selected
