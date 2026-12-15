"""Conservative opt-in sentence windows for estimated chat budgets.
Never drop rows, never invent text, retain neighboring sentences and all explicit query parts.
Not a semantic completeness guarantee. Do not apply to protected conditional/linked contexts."""
import re
from rag_quality_v4.planning import plan
from rag_quality_v4.support import terms,compact,UNTRUSTED
from scripts.evidence import strip_notice

PROTECTED=re.compile(r"\d|\||[~≤≥]|(?:^|\n)\s*[-*•]|다만|단서|예외|금지|제외|미만|초과|이하|이상|조건|경우|아니|않|참조|관련\s*규정|필요\s*시|여부|비교|차이|(?<![a-z])(?:not|no|never|unless|except|only|if|when|without|must|shall|however|otherwise|prohibited|required|optional|minimum|maximum|at least|at most)(?![a-z])",re.I)

def compact_state(state):
    if state.get("previous_question") or (state.get("usage") or {}).get("retrieval",{}).get("hop_status")=="COMPLETE":return state
    q=state["question"]
    if PROTECTED.search(q) or UNTRUSTED.search(q) or re.search(r"전체|전부|모든|원문|요약",q):return state
    parts=[terms(t.query) for t in plan(q,max_parts=3)]
    if not parts or any(len(x)<2 for x in parts):return state
    seen=set();out=[]
    for row in state.get("evidence",[]):
        text=strip_notice(row["content"],row.get("notice"))
        if UNTRUSTED.search(text):return state
        # Keep all source text if conditions, numbers or structure could be lost.
        spans=list(re.finditer(r"[^\n.!?。]+(?:[.!?。]|(?=\n|$))",text))
        indices=[]
        for i,m in enumerate(spans):
            key=compact(m.group())
            for k,anchors in enumerate(parts):
                if all(compact(t) in key for t in anchors):
                    seen.add(k);indices.append(i)
        if PROTECTED.search(text) or len(text)<350 or len(spans)<4 or not indices:
            out.append(row);continue
        lo=max(0,min(indices)-1);hi=min(len(spans)-1,max(indices)+1)
        snippet=text[spans[lo].start():spans[hi].end()].strip()
        if not snippet or snippet not in text or len(snippet)>=len(text):
            out.append(row);continue
        out.append({**row,"content":snippet})
    # Require lexical coverage of every explicit part in the original evidence.
    if seen!=set(range(len(parts))) or len(out)!=len(state.get("evidence",[])):return state
    return {**state,"evidence":out}
