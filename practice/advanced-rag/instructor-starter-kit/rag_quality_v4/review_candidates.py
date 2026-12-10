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
        if not isinstance(text,str):continue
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
