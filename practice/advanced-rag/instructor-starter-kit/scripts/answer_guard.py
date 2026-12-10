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
        check_signed_constraints(segment,support)
        normalized = re.sub(r"\s+","",support)
        for ref in LEGAL_REF.findall(segment):
            if re.sub(r"\s+","",ref) not in normalized:
                raise ValueError("unsupported explicit legal reference")
        pos = match.end()
    if NUM.search(text[pos:]):
        raise ValueError("uncited numeric claim")
    if LEGAL_REF.search(text[pos:]):
        raise ValueError("uncited explicit legal reference")

# Explicitly preserve signed values, recognized measurement comparators and ranges.
# Conservative textual matching only; cannot prove semantic entailment.
from agentic.verify import NUMBER_PATTERN, MEASURE, UNIT_EQUIV
SIGNED_PATTERN = r"(?<!\d)[+\-−]?" + NUMBER_PATTERN
SIGNED = re.compile(SIGNED_PATTERN)
SIGNED_MEASURE = re.compile(MEASURE.pattern.replace(NUMBER_PATTERN, SIGNED_PATTERN))
COMPARATORS = {"이하":"le","이내":"le","최대":"le","미만":"lt",
               "이상":"ge","최소":"ge","초과":"gt"}
RANGE = re.compile(r"("+SIGNED_PATTERN+r")\s*(?:~|～|–|—|부터|(?<=\d)-(?=\d))\s*("+SIGNED_PATTERN+r")")
def signed_key(value):
    return number_key(value).replace("−","-").lstrip("+")
def range_normalized(text):
    return re.sub(r"(?<=\d)-(?=\d)", "~", text)
def constraints(text):
    text=range_normalized(text)
    result=set()
    for m in SIGNED_MEASURE.finditer(text):
        before=re.search(r"(최대|최소)\s*$",text[:m.start()])
        after=re.match(r"\s*(이하|이내|미만|이상|초과)",text[m.end():])
        cmp=after or before
        result.add((signed_key(m.group("number")),UNIT_EQUIV.get(m.group("unit"),m.group("unit")),
                    COMPARATORS[cmp.group(1)] if cmp else "eq"))
    return result
def ranges(text):
    return {(signed_key(m.group(1)),signed_key(m.group(2))) for m in RANGE.finditer(range_normalized(text))}
def check_signed_constraints(segment,support):
    left=range_normalized(segment)
    right=range_normalized(support)
    if not {signed_key(n) for n in SIGNED.findall(left)}.issubset({signed_key(n) for n in SIGNED.findall(right)}):
        raise ValueError("unsupported signed number")
    if not constraints(left).issubset(constraints(right)):
        raise ValueError("unsupported measurement comparison")
    if not ranges(left).issubset(ranges(right)):
        raise ValueError("unsupported range")

def validate_coverage(text):
    """Require cited prose on every factual line/table row; no code in LCEL answers.
    Headings and table headers are structural, not evidence. Not semantic verification.
    """
    if re.search(r"[\x60]|(?m:^\s*(?:>\s*)*~{3,})",text):
        raise ValueError("code not supported in structured answer")
    lines=text.splitlines()
    body_count=0
    group=re.compile(r"(?:[ \t]*\[출처:[^\]\r\n]+\])+")
    divider=re.compile(r"^\s*\|?[\s:|-]+\|?\s*$")
    for i,line in enumerate(lines):
        if not line.strip() or divider.fullmatch(line):
            continue
        if re.match(r"^\s*#{1,6}\s+\S",line) and not CITE.search(line):
            if NUM.search(line) or LEGAL_REF.search(line):
                raise ValueError("uncited factual heading")
            continue
        if "|" in line and i+1<len(lines) and divider.fullmatch(lines[i+1]) and "-" in lines[i+1]:
            if NUM.search(line) or LEGAL_REF.search(line):
                raise ValueError("uncited factual table header")
            continue
        pos=0
        for m in group.finditer(line):
            segment=line[pos:m.start()]
            segment=re.sub(r"^\s*(?:>\s*)?(?:[-+*]|\d+[.)])\s+","",segment)
            if not re.search(r"[가-힣A-Za-z0-9]",segment):
                raise ValueError("citation without body")
            # Separate sentences must each carry a citation; table rows use row-level coverage.
            if "|" not in line and re.search(r"(?<=[.!?。])\s+[가-힣A-Za-z0-9]",segment):
                raise ValueError("uncited sentence before citation")
            body_count+=1
            pos=m.end()
        if re.search(r"[가-힣A-Za-z0-9]",line[pos:]):
            raise ValueError("uncited answer text")
    if not body_count:
        raise ValueError("missing cited body")
