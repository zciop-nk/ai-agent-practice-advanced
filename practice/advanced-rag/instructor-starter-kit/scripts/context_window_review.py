"""Offline-only evidence selection after retrieval, not an answer or production compressor."""
import re
from rag_quality_v4.review_candidates import review_terms
from rag_quality_v4.support import compact,UNTRUSTED
from scripts.evidence import strip_notice

def sentence_windows(question,rows,*,max_chars=320,limit=2):
    if not 1<=limit<=4 or not 80<=max_chars<=600:raise ValueError("invalid window budget")
    if UNTRUSTED.search(question):return []
    anchors=review_terms(question)
    if not anchors:return []
    q=compact(" ".join(anchors))
    grams=lambda s:{s[i:i+3] for i in range(max(0,len(s)-2))}
    qg=grams(q);ranked=[]
    for rank,row in enumerate(rows,1):
        raw=row.get("content") or ""
        if not isinstance(raw,str) or UNTRUSTED.search(raw):continue
        text=strip_notice(raw,row.get("notice"))
        matches=list(re.finditer(r"[^\n。！？]+?(?:[。！？]|[.!?](?=\s|$)|(?=\n|$))",text))
        for i,m in enumerate(matches):
            s=m.group().strip()
            if not 8<=len(s)<=max_chars:continue
            key=compact(s)
            hits=sum(compact(t) in key for t in anchors)
            sim=len(qg&grams(key))/max(1,len(qg))
            if not hits and sim<.1:continue
            # Keep a contiguous neighbor if it fits. Never concatenate unrelated spans.
            a,b=m.start(),m.end()
            if i>0 and b-matches[i-1].start()<=max_chars:a=matches[i-1].start()
            if i+1<len(matches) and matches[i+1].end()-a<=max_chars:b=matches[i+1].end()
            excerpt=text[a:b].strip()
            if excerpt not in raw:continue
            score=.65*hits/len(anchors)+.35*sim
            ranked.append((score, -rank, -len(excerpt), str(row["id"]),excerpt,row))
    out=[];seen=set()
    for _,_,_,cid,excerpt,row in sorted(ranked,key=lambda x:x[:5],reverse=True):
        if cid in seen:continue
        seen.add(cid);out.append({**row,"content":excerpt})
        if len(out)==limit:break
    return out

def qa_window(rows,pred,*,max_chars=320):
    """Return a literal window around a validated QA span, never release it as an answer."""
    if not pred or not 80<=max_chars<=600:return []
    rank=pred.get("rank")
    if type(rank) is not int or not 1<=rank<=len(rows):return []
    row=rows[rank-1];text=row["content"]
    a,b=pred.get("start"),pred.get("end")
    if type(a) is not int or type(b) is not int or not 0<=a<b<=len(text) or b-a>max_chars:return []
    if pred.get("text")!=text[a:b] or UNTRUSTED.search(text):return []
    # Bounded contiguous excerpt around the model span; may cut a sentence.
    lo=max(0,a-(max_chars-(b-a))//2);hi=min(len(text),lo+max_chars)
    lo=max(0,hi-max_chars)
    excerpt=text[lo:hi].strip()
    if not excerpt or pred["text"] not in excerpt or excerpt not in text:return []
    return [{**row,"content":excerpt}]

def fill_review_budget(question,rows,pred,alternatives,estimate,*,limit=608):
    """Offline candidate: never delete the baseline literal window to make room.
    Measure the entire serialized payload; only accept an extension that fits.
    No semantic answer, no use of gold labels, no automatic production promotion.
    """
    if type(limit) is not int or limit<=0:raise ValueError("invalid token limit")
    base=qa_window(rows,pred)
    if not base or estimate(question,base)>limit:return base
    current=base
    # First try a modest expansion of the same source, preserving the baseline.
    for size in (560,480,400,360):
        candidate=qa_window(rows,pred,max_chars=size)
        if candidate and base[0]["content"] in candidate[0]["content"] and estimate(question,candidate)<=limit:
            current=candidate
            break
    # Additional source is allowed only if the original baseline is still present.
    # Try short literal windows on competing sources, in score order.
    for alt in alternatives:
        if alt.get("rank")==pred.get("rank"):continue
        for size in (160,120,80):
            extra=qa_window(rows,alt,max_chars=size)
            if not extra or str(extra[0]["id"])==str(current[0]["id"]):continue
            candidate=[*current,*extra]
            if estimate(question,candidate)<=limit:return candidate
    return current

def add_alternative_window(question,rows,baseline,alternatives,estimate,*,limit=608):
    """Review-only: keep every baseline byte and try a second model's literal span.
    An alternate span in the same row is allowed only as a contiguous extension.
    """
    if not baseline or estimate(question,baseline)>limit:return baseline
    current=[dict(r) for r in baseline]
    for pred in alternatives:
        for size in (160,120,80):
            extra=qa_window(rows,pred,max_chars=size)
            if not extra:continue
            row=extra[0]
            existing=next((i for i,r in enumerate(current) if str(r["id"])==str(row["id"])),None)
            if existing is None:
                if len(current)>=2:continue
                candidate=[*current,row]
            else:
                old=current[existing]["content"];new=row["content"]
                if new in old:continue
                original=rows[pred["rank"]-1]["content"]
                # Unique literal offsets avoid choosing a different repeated paragraph.
                if original.count(old)!=1 or original.count(new)!=1:continue
                a,b=original.index(old),original.index(new)
                joined=original[min(a,b):max(a+len(old),b+len(new))]
                if len(joined)>600:continue
                candidate=[dict(r) for r in current]
                candidate[existing]={**current[existing],"content":joined}
            if estimate(question,candidate)<=limit:
                current=candidate
                break
    return current
