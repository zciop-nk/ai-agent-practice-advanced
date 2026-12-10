"""Conservative LCEL citation and quantity checks; not semantic entailment.

Answer text is untrusted. Citations inside code, links, escaped markup or HTML
are not accepted as evidence. The supported answer contract is plain Markdown
prose, lists and tables; use a separate citation outside other markup.
"""
import re
from agentic.verify import NUM, number_key, measured_pairs, SECRET
from scripts.evidence import strip_notice

CITE = re.compile(r"\[출처:\s*([^\]\r\n]+?)\s*\]")
FENCE = re.compile(r"(?m)^[ \t]*(?:>[ \t]*)*(?:(?:[-+*]|\d+[.)])[ \t]+)?(\x60{3,}|~{3,})[^\n]*$")
INLINE_CODE = re.compile(r"(\x60+)[\s\S]*?\1(?!\x60)")
# Conservative rejection rather than trying to implement CommonMark ourselves.
LINK = re.compile(r"\[[^\]\n]*\]\s*(?:\(|\[)")
HTML = re.compile(r"<[^>]*>")
LEGAL_REF = re.compile(r"산업안전보건법|[가-힣]+법\s*제\s*\d+\s*조|제\s*\d+\s*조(?:\s*제\s*\d+\s*항)?")

def visible_citations(text):
    """Reject ambiguous/hidden citation syntax rather than counting it."""
    if SECRET.search(text):
        raise ValueError("unsafe answer text")
    # A fenced block, including an unclosed fence, cannot supply citations.
    open_fence = None
    for line in text.splitlines():
        m = FENCE.match(line)
        if m:
            mark = m.group(1)
            if open_fence is None:
                open_fence = mark
            elif mark[0] == open_fence[0] and len(mark) >= len(open_fence):
                open_fence = None
            if CITE.search(line):
                raise ValueError("inline citations in code")
            continue
        if (open_fence or line.startswith(("    ", "\t"))) and CITE.search(line):
            raise ValueError("inline citations in code")
    for m in INLINE_CODE.finditer(text):
        if CITE.search(m.group(0)):
            raise ValueError("inline citations in ambiguous markup")
    # The renderer does not expose model-provided links or HTML. Reject them in
    # structured answers to avoid claiming evidence in non-visible content.
    if HTML.search(text) or LINK.search(CITE.sub("",text)):
        raise ValueError("inline citations in ambiguous markup")
    if re.search(r"\\\[출처:", text) or re.search(r"!\[출처:",text) or re.search(r"\[출처:[^\]\r\n]+\]\s*(?:[:(]|\[(?!출처:))", text):
        raise ValueError("inline citations in escaped or linked markup")
    return CITE.findall(text)

def check_quantities(text, evidence):
    """Check numbers/recognized unit pairs against the adjacent cited evidence.
    This does not establish the factual relationship or legal applicability.
    """
    ev = {str(e["id"]): strip_notice(e.get("content") or e.get("text") or "", e.get("notice")) for e in evidence}
    visible_citations(text)
    # Ignore ordered-list markers, not numeric claims.
    text = re.sub(r"(?m)^\s*\d+[.)]\s+", "", text)
    group = re.compile(r"(?:[ \t]*\[출처:[^\]\r\n]+\])+")
    pos = 0
    for match in group.finditer(text):
        segment = text[pos:match.start()]
        ids = CITE.findall(match.group(0))
        support = "\n".join(ev.get(cid, "") for cid in ids)
        nums = {number_key(n) for n in NUM.findall(support)}
        if any(number_key(n) not in nums for n in NUM.findall(segment)):
            raise ValueError("unsupported number in cited segment")
        if not measured_pairs(segment).issubset(measured_pairs(support)):
            raise ValueError("unsupported unit in cited segment")
        normalized = re.sub(r"\s+","",support)
        for ref in LEGAL_REF.findall(segment):
            if re.sub(r"\s+","",ref) not in normalized:
                raise ValueError("unsupported explicit legal reference")
        pos = match.end()
    if NUM.search(text[pos:]):
        raise ValueError("uncited numeric claim")
    if LEGAL_REF.search(text[pos:]):
        raise ValueError("uncited explicit legal reference")
