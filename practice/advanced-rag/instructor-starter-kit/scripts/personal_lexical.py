"""Shared bounded personal keyword terms and matching for SQL and offline ranking."""
import re
import math
from agentic.retrieval import keyword_terms

CODE = re.compile(r"(?<![A-Za-z0-9_-])(?:[A-Za-z][A-Za-z0-9]*[-_]\d+[A-Za-z0-9_-]*|[A-Za-z]+\d+[A-Za-z0-9]*)(?![A-Za-z0-9_-])")
ARTICLE = re.compile(r"제\s*\d+\s*조")
TERM = re.compile(r"[가-힣a-z0-9]+(?:[-_][a-z0-9]+)*")

def exact_terms(text):
    return list(dict.fromkeys([m.group().lower() for m in CODE.finditer(text)]
                              + [re.sub(r"\s+","",m.group()) for m in ARTICLE.finditer(text)]))

def personal_terms(text):
    exact = exact_terms(text)
    # Do not turn a code into a competing generic prefix; retain other words.
    rest = ARTICLE.sub(" ", CODE.sub(" ", text))
    return list(dict.fromkeys(t for t in exact + keyword_terms(rest, max_terms=100)
                              if len(t)<=100 and TERM.fullmatch(t)))[:8]

def term_pattern(term):
    if not isinstance(term,str) or not 1<=len(term)<=100 or not TERM.fullmatch(term):
        raise ValueError("Invalid lexical search terms")
    if ARTICLE.fullmatch(term):
        return "제\\s*"+term[1:-1]+"\\s*조"
    if CODE.fullmatch(term):
        return r"(?<![a-z0-9_-])"+re.escape(term)+r"(?![a-z0-9_-])"
    return term

def count_term(term, text):
    return sum(1 for _ in re.finditer(term_pattern(term), text.lower()))

def personal_bm25(terms, docs):
    if not terms or not docs:
        return []
    lengths=[max(len(d["content"]),1) for d in docs]
    avg=sum(lengths)/len(lengths)
    counts=[{t:count_term(t,d["content"]) for t in terms} for d in docs]
    df={t:sum(c[t]>0 for c in counts) for t in terms}
    out=[]
    for d,dl,tf in zip(docs,lengths,counts):
        score=sum(math.log(1+(len(docs)-df[t]+.5)/(df[t]+.5))*tf[t]*2.5/
                  (tf[t]+1.5*(.25+.75*dl/avg)) for t in terms if tf[t])
        if score>0:
            out.append((score,d))
    return sorted(out,key=lambda x:(-x[0],str(x[1]["id"])))
