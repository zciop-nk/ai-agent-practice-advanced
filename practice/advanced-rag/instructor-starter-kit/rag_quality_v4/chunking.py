"""Offset-preserving experimental chunking. Original page text is never rewritten."""
from __future__ import annotations

import re
from dataclasses import dataclass

STRATEGIES = ('fixed', 'boundary', 'parent_child')

@dataclass(frozen=True)
class Span:
    start: int
    end: int


def spans(text: str, size: int, overlap: int, *, boundary: bool = False) -> list[Span]:
    if not 0 <= overlap < size:
        raise ValueError('require 0 <= overlap < size')
    if not text.strip():
        return []
    n = len(text)
    # Prefer paragraph, sentence, line, then word boundaries near the window end.
    # Hard split only when none are available; never discard characters.
    groups = [
        [m.end() for m in re.finditer(r'\n\s*\n', text)],
        [m.end() for m in re.finditer(r'[.!?。！？](?=\s|$)', text)],
        [m.end() for m in re.finditer(r'\n', text)],
        [m.end() for m in re.finditer(r'\s+', text)],
    ] if boundary else []
    words = groups[-1] if groups else []
    result = []
    start = 0
    while start < n:
        end = min(start + size, n)
        if boundary and end < n:
            lower = start + max(overlap + 1, size // 2)
            for group in groups:
                candidates = [p for p in group if lower <= p <= end]
                if candidates:
                    end = candidates[-1]
                    break
        if text[start:end].strip():
            result.append(Span(start, end))
        if end == n:
            break  # No fully redundant tail after reaching the end.
        target = max(start + 1, end - overlap)
        if boundary and overlap:
            # Align start to a word boundary within the overlap, if possible.
            options = [p for p in words if target <= p < end]
            if options:
                target = options[0]
        start = target
    return result


def build_chunks(pages, digest: str, source: str, *, size: int, overlap: int, strategy: str):
    if strategy not in STRATEGIES:
        raise ValueError('unknown experimental strategy')
    if not 0 <= overlap < size:
        raise ValueError('require 0 <= overlap < size')
    # Keep alternate IDs isolated from the lecture's sha:page:offset namespace.
    prefix = f'{digest}-{strategy}-{size}-{overlap}'
    rows, parents = [], {}
    for page, text in pages:
        if not text.strip():
            continue
        parent_id = f'{prefix}:{page}:parent'
        if strategy == 'parent_child':
            parents[parent_id] = {'id': parent_id, 'source': source, 'page': page,
                                  'content': text.strip()}
        for span in spans(text, size, overlap, boundary=strategy != 'fixed'):
            raw=text[span.start:span.end]
            left=len(raw)-len(raw.lstrip())
            right=len(raw.rstrip())
            row = {'id': f'{prefix}:{page}:{span.start}', 'source': source,
                   'page': page, 'content': raw.strip(),
                   'start': span.start, 'end': span.end,
                   'content_start':span.start+left, 'content_end':span.start+right}
            if strategy == 'parent_child':
                row['parent_id'] = parent_id
            rows.append(row)
    return rows, parents


def expand_parents(selected, indexed, parents, *, max_chars=6000):
    """Expand only selected children; deduplicate parents and respect total budget.

    If a parent does not fit, retain its selected child when possible. No truncation.
    IDs and source offsets remain traceable. This is not answer verification.
    """
    if max_chars < 1:
        raise ValueError('max_chars must be positive')
    by_id = {r['id']: r for r in indexed}
    result, seen = [], set()
    remaining = max_chars
    for r in selected:
        child = by_id.get(r['id'], r)
        parent = parents.get(child.get('parent_id'))
        if parent and parent['id'] in seen:
            continue
        candidate = parent if parent and len(parent['content']) <= remaining else child
        if candidate['id'] in seen or len(candidate['content']) > remaining:
            continue
        result.append(candidate)
        seen.add(candidate['id'])
        remaining -= len(candidate['content'])
    return result


def contained_tails(rows):
    """Count chunks whose text is fully contained in a longer same-page chunk."""
    return sum(any(a['page'] == b['page'] and len(a['content']) < len(b['content'])
                   and a['content'] in b['content'] for b in rows)
               for a in rows)

def validate_alignment(row, page_text):
    start,end=row.get("content_start"),row.get("content_end")
    return (type(start) is int and type(end) is int and
            0<=start<end<=len(page_text) and
            page_text[start:end]==row.get("content"))

def coverage_report(rows,pages):
    """Exact non-whitespace coverage for each native page; no fabricated geometry."""
    grouped={}
    for row in rows:
        grouped.setdefault(row["page"],[]).append(row)
    results=[]
    for page,text in pages:
        spans=grouped.get(page,[])
        covered=bytearray(len(text))
        valid=all(validate_alignment(r,text) for r in spans)
        for row in spans:
            if validate_alignment(row,text):
                for i in range(row["content_start"],row["content_end"]):
                    covered[i]=1
        total=sum(not c.isspace() for c in text)
        count=sum(not c.isspace() and bool(covered[i]) for i,c in enumerate(text))
        results.append({"page":page,"aligned":valid,"nonspace_total":total,
                        "nonspace_covered":count,"coverage":count/total if total else 1.0})
    return results
