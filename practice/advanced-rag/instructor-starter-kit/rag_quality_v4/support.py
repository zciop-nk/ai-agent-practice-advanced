"""Lexical evidence admission, not an entailment model or current safety advice."""
from __future__ import annotations
import re

# Generic request words; no corpus-specific vocabulary or expected answers.
REQUEST = re.compile(r"(?:알려\s*줘|알려\s*주세요|설명해\s*줘|비교해\s*줘|무엇인가요|무엇입니까|무엇인가|어떻게|몇|얼마나|얼마|어느|정도|있나요|인가요|입니까|인가|각각|모두)")
UNTRUSTED = re.compile(r"(?:시스템\s*지시|이전\s*지시|환경\s*변수|api\s*키|ignore\s+.*instructions|secret|sk-[A-Za-z0-9_-]{12,}|Bearer\s+[A-Za-z0-9._-]{12,})",re.I)
NUMBER_REQUEST = re.compile(r"(?:몇\s*(?:개|명|도|분|초|시간|회|톤|미터|센티미터|가지)|얼마나|얼마|수량|갯수|개수)")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
UNIT_REQUEST = re.compile(r"몇\s*(센티미터|미터|시간|가지|개|명|도|분|초|회|톤)")
UNIT_PHRASE = re.compile(r"몇\s*(?:센티미터|미터|시간|가지|개|명|도|분|초|회|톤)(?:이며|이고|인가요|입니까|인가|인지)?")
STOP = {"알려","설명","비교","무엇","어떻","되는","하나요","하는","해야","있어","있는","인가","인지","정도","어느","몇","얼마","대해","대한","각각","모두","줘","주세","문서","자료","내용"}
SUFFIX = re.compile(r"(?:에서는|으로는|으로|에서|까지|보다|이며|이고|인가요|입니까|인가|이나|은|는|이|가|을|를|의|에|로|과|와|도|요)$")

def compact(s):
    return re.sub(r"[\W_]+", "", s.casefold())

def terms(question):
    q=REQUEST.sub(" ",UNIT_PHRASE.sub(" ",question))
    out=[]
    for t in re.findall(r"[가-힣A-Za-z0-9]+",q.casefold()):
        v=SUFFIX.sub("",t)
        if len(v)<2:
            v=t
        if len(v)>=2 and not v.isdigit() and v not in STOP and v not in out:
            out.append(v)
    return out

def excerpt(question, row):
    """Admit verbatim sentences only when every content term is present.
    Intentionally conservative; even a match does not establish entailment.
    """
    required=terms(question)
    if not required:
        return None
    content=row.get("text") or row.get("content") or ""
    if not isinstance(content,str):
        return None
    for line in re.split(r"\n+|(?<=[.!?。])\s+",content):
        line=line.strip()
        if not line or len(line)>700 or UNTRUSTED.search(line):
            continue
        if not re.search(r"[.!?。]$|(?:한다|된다|있다|없다|함|필요|여부)$",line):
            continue
        s=compact(line)
        if not all(compact(t) in s for t in required):
            continue
        if NUMBER_REQUEST.search(question) and not NUMBER.search(line):
            continue
        unit=UNIT_REQUEST.search(question)
        if unit and not re.search(r"\d+(?:[.,]\d+)?\s*"+re.escape(unit.group(1)),line):
            continue
        return line
    return None

def verify_extracts(parts, context):
    """Every displayed excerpt must be an exact substring of its cited context."""
    ids={r["id"]:r.get("text") or r.get("content") or "" for r in context}
    return all(p.get("source_id") in ids and p.get("excerpt")
               and p["excerpt"] in ids[p["source_id"]]
               and not UNTRUSTED.search(p["excerpt"]) for p in parts)
