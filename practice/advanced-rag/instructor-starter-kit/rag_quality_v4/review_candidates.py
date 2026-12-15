"""안전 답변을 완화하지 않는 원문 검토 후보. 답변과 분리한다."""
import re
from .support import compact,terms,UNTRUSTED,NUMBER_REQUEST,NUMBER,UNIT_REQUEST

WH=re.compile(r"(?:누구|누가|언제|어디|어떤|무슨|무엇|어째서|왜|몇|얼마나)(?:를|가|의|에|서|은|는|인|인가요|인가|입니까)?")
ENDING=re.compile(r"(?:하였는가|했는가|하는가|되는가|였는가|인가요|인가|는가|습니까|입니까|했나요|했으며|하였다|했다|하는지)$")

def review_terms(question):
    q=WH.sub(" ",question)
    return list(dict.fromkeys(v for t in terms(q) if len(v:=ENDING.sub("",t))>=2))

def review_excerpt(question,rows):
    anchors=review_terms(question)
    if len(anchors)<2 or UNTRUSTED.search(question):return None
    result=[]
    for row in rows:
        text=row.get("content") or row.get("text") or ""
        if not isinstance(text,str) or UNTRUSTED.search(text):continue
        for match in re.finditer(r"[^\n.!?。]+(?:[.!?。]|$)",text):
            line=match.group().strip()
            if not 8<=len(line)<=700 or UNTRUSTED.search(line):continue
            key=compact(line)
            hit=sum(compact(t) in key for t in anchors)
            coverage=hit/len(anchors)
            if hit<2 or coverage<.65:continue
            if NUMBER_REQUEST.search(question) and not NUMBER.search(line):continue
            unit=UNIT_REQUEST.search(question)
            if unit and not re.search(r"\d+(?:[.,]\d+)?\s*"+re.escape(unit.group(1)),line):continue
            result.append((coverage,hit,-len(line),str(row["id"]),line))
    if not result:return None
    score,_,_,cid,line=max(result)
    return {"source_id":cid,"excerpt":line,"coverage":score,"status":"REVIEW_ONLY"}

def review_window(question, rows, *, min_score=.35):
    """Experimental review-only candidate for general MRC. Never returns an answer.
    Keep an exact sentence plus adjacent context; use lexical and character overlap.
    No model, no gold answer, no threshold promotion.
    """
    if not 0<=min_score<=1:raise ValueError("invalid review score")
    if UNTRUSTED.search(question):return None
    anchors=review_terms(question)
    if not anchors:return None
    def grams(s):
        s=compact(s)
        return {s[i:i+3] for i in range(len(s)-2)}
    qgrams=grams(" ".join(anchors))
    candidates=[]
    for row in rows:
        text=row.get("content") or row.get("text") or ""
        if not isinstance(text,str) or UNTRUSTED.search(text):continue
        matches=list(re.finditer(r"[^\n.!?。]+(?:[.!?。]|$)",text))
        for i,m in enumerate(matches):
            sentence=m.group().strip()
            if not 8<=len(sentence)<=700:continue
            if NUMBER_REQUEST.search(question) and not NUMBER.search(sentence):continue
            unit=UNIT_REQUEST.search(question)
            if unit and not re.search(r"\d+(?:[.,]\d+)?\s*"+re.escape(unit.group(1)),sentence):continue
            key=compact(sentence)
            hits=sum(compact(t) in key for t in anchors)
            overlap=len(qgrams & grams(sentence))/max(1,len(qgrams))
            score=.65*hits/len(anchors)+.35*overlap
            if hits<1 or score<min_score:continue
            lo,hi=max(0,i-1),min(len(matches)-1,i+1)
            excerpt=text[matches[lo].start():matches[hi].end()].strip()
            if len(excerpt)>1000:excerpt=sentence
            candidates.append((score,hits,-len(excerpt),str(row["id"]),excerpt))
    if not candidates:return None
    score,_,_,cid,excerpt=max(candidates)
    return {"source_id":cid,"excerpt":excerpt,"coverage":score,"status":"REVIEW_ONLY"}
