"""Strict extractive grounding candidate; not semantic entailment.

Each cited line or sentence must be a normalized substring of one of its own
sources. This intentionally rejects paraphrases and is opt-in.
"""
import re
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
