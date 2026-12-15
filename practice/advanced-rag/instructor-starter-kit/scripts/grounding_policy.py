"""Strict extractive grounding candidate; not semantic entailment.

Each cited line or sentence must be a normalized substring of one of its own
sources. This intentionally rejects paraphrases and is opt-in.
"""
import re

class GroundingExecutionError(RuntimeError):
    """검증기 실행 실패. 근거 불일치와 구분한다."""

from scripts.answer_guard import CITE
from scripts.evidence import strip_notice

def normalize(s):
    return re.sub(r"\s+","",s).strip(" .。!?")

def check_extractive(answer,evidence):
    ev={str(e["id"]):normalize(strip_notice(e.get("content") or e.get("text") or "",e.get("notice")))
        for e in evidence}
    for line in answer.splitlines():
        if not CITE.search(line):
            continue # structural lines already checked by validate_coverage
        pos=0
        for m in re.finditer(r"(?:[ \t]*\[출처:[^\]\r\n]+\])+",line):
            segment=line[pos:m.start()]
            segment=re.sub(r"^\s*(?:>\s*)?(?:[-+*]|\d+[.)])\s+","",segment)
            segment=segment.strip(" |").replace("**","").replace("__","")
            # Table rows can have independent cells; each must be supported.
            pieces=[normalize(x) for x in segment.split("|") if normalize(x)]
            ids=CITE.findall(m.group())
            if not pieces or any(not any(piece in ev.get(cid,"") for cid in ids) for piece in pieces):
                raise ValueError("extractive grounding rejected")
            pos=m.end()

def nli_claims(answer,evidence):
    """Bounded claim/source pairs. Structural lines already pass coverage checks."""
    ev={str(e["id"]):strip_notice(e.get("content") or e.get("text") or "",e.get("notice"))
        for e in evidence}
    claims=[]
    group=re.compile(r"(?:[ \t]*\[출처:[^\]\r\n]+\])+")
    for line in answer.splitlines():
        pos=0
        for match in group.finditer(line):
            segment=line[pos:match.start()]
            segment=re.sub(r"^\s*(?:>\s*)?(?:[-+*]|\d+[.)])\s+","",segment)
            segment=segment.replace("**","").replace("__","").strip(" |")
            ids=CITE.findall(match.group())
            if not segment or len(segment)>1000 or not 1<=len(ids)<=4:
                raise ValueError("NLI claim out of bounds")
            if any(not ev.get(cid) for cid in ids):
                raise ValueError("NLI evidence missing")
            claims.append((segment,[ev[cid] for cid in ids]))
            pos=match.end()
    if not claims or len(claims)>24 or sum(len(sources) for _,sources in claims)>48:
        raise ValueError("NLI pair budget exceeded")
    return claims

def check_nli(answer,evidence,scorer,*,min_entailment=.90,max_contradiction=.20):
    """Local model signal, not a proof of truth. Reject conflicting sources and
    claims without sufficiently supported evidence; no extra provider requests.
    """
    import math
    if not 0<=max_contradiction<min_entailment<=1:
        raise ValueError("invalid NLI thresholds")
    claims=nli_claims(answer,evidence)
    pairs=[(source,claim) for claim,sources in claims for source in sources]
    try:
        measured=scorer(pairs)
        scores=list(measured)
    except Exception as exc:
        raise GroundingExecutionError("NLI execution failed") from exc
    if len(scores)!=len(pairs):
        raise GroundingExecutionError("invalid NLI score count")
    pos=0
    for _,sources in claims:
        current=scores[pos:pos+len(sources)]
        pos+=len(sources)
        for s in current:
            if not isinstance(s,dict) or set(s)!={"entailment","neutral","contradiction"}:
                raise GroundingExecutionError("invalid NLI labels")
            if not all(type(v) in (float,int) and math.isfinite(v) and 0<=v<=1 for v in s.values()) or abs(sum(s.values())-1)>.01:
                raise GroundingExecutionError("invalid NLI probabilities")
        if max(s["entailment"] for s in current)<min_entailment or any(s["contradiction"]>max_contradiction for s in current):
            raise ValueError("NLI grounding rejected")
    return getattr(measured,"metrics",{})
