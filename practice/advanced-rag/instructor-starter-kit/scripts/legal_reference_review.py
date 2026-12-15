"""Conservative legal-reference review candidate; never automatically used for LIVE.
Only same versioned document, explicit single article heading and one reference.
"""
import re
from scripts.personal_lexical import exact_terms
from rag_quality_v4.support import UNTRUSTED

HEADING=re.compile(r"^\s*(제\s*\d+\s*조)\s*\(")
RELATION=re.compile(r"(제\s*\d+\s*조)(?:제\s*\d+\s*항)?(?:\s*각\s*호)?(?:의\s*기준에\s*맞는|에\s*따른|에\s*따라)")
COMPOUND=re.compile(r"제\s*\d+\s*조\s*의\s*\d+")
INTENT=re.compile(r"참조|연결|인용|따른\s*기준")
def article(text):
    m=HEADING.match(text)
    return re.sub(r"\s+","",m[1]) if m else None

def candidate(question, first, pool):
    anchors=exact_terms(question)
    if not INTENT.search(question) or len(anchors)!=1 or COMPOUND.search(question):return None
    anchor=anchors[0]
    origins=[r for r in first if article(r["content"])==anchor]
    if len(origins)!=1:return None
    row=origins[0];text=row["content"]
    if UNTRUSTED.search(text) or COMPOUND.search(text):return None
    scope=tuple(row.get(k) for k in ("document_id","version","material","source"))
    if not all(isinstance(v,str) and v for v in scope):return None
    # Ambiguity includes references not captured by the conservative relation grammar.
    other=set(exact_terms(text))-{anchor}
    refs={re.sub(r"\s+","",m[1]) for m in RELATION.finditer(text)}-{anchor}
    if len(refs)!=1 or refs!=other:return None
    target=next(iter(refs))
    hits=[r for r in pool if tuple(r.get(k) for k in ("document_id","version","material","source"))==scope and
          article(r["content"])==target and not UNTRUSTED.search(r["content"]) and not COMPOUND.search(r["content"])]
    if len(hits)!=1:return None
    return {"anchor_id":row["id"],"target_id":hits[0]["id"],"article":target,"review_required":True}

def public_examples():
    # Short verbatim excerpts from dated official legal text. Not a legal opinion; no full article coverage.
    src="https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1028063341"
    common={"document_id":"safety-rule-450","version":"2026-03-02","source":src,"material":"public-law"}
    a={**common,"id":"43","content":"제43조(개구부 등의 방호 조치)\n제42조제2항 각 호의 기준에 맞는 추락방호망을 설치하여야 한다."}
    b={**common,"id":"42","content":"제42조(추락의 방지)\n추락방호망은 수평으로 설치하고, 망의 처짐은 짧은 변 길이의 12퍼센트 이상이 되도록 할 것"}
    q="제43조 참조 기준"
    # Source excerpts are selected from the official text, not full source chunks; test relation only.
    law={**common,"document_id":"safety-act-21534","version":"2026-12-08","source":"https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&chrClsCd=010202&efYd=20261027&lsiSeq=291447&urlMode=lsInfoP","id":"40","content":"제40조(근로자의 안전조치 및 보건조치 준수) 근로자는 제38조 및 제39조에 따라 사업주가 한 조치로서 고용노동부령으로 정하는 조치 사항을 지켜야 한다."}
    return [
        ("single_reference",q,[a],[b],"42"),
        ("missing_target",q,[a],[],None),
        ("different_version",q,[a],[{**b,"version":"different"}],None),
        ("different_document",q,[a],[{**b,"document_id":"different"}],None),
        ("ambiguous_actual_reference","제40조 참조 기준",[law],[],None),
        ("duplicate_target",q,[a],[b,{**b,"id":"42-duplicate"}],None)
    ]

def evaluate():
    from scripts.multihop import bridge
    cases=[]
    for name,q,first,pool,wanted in public_examples():
        old=bridge(q,first);new=candidate(q,first,pool)
        got=new["target_id"] if new else None
        cases.append({"case":name,"expected":wanted,"candidate":got,"old_link":bool(old),"pass":got==wanted})
    return {"scope":"short actual legal text excerpts; one positive link and five scoped negative variations, not full article completeness or legal advice","cases":cases,"passed":sum(c["pass"] for c in cases),"promotion_allowed":False}
