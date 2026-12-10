"""Offset-preserving experimental chunking. Original page text is never rewritten."""
from __future__ import annotations

import re
from bisect import bisect_left,bisect_right
from dataclasses import dataclass

STRATEGIES = ('fixed', 'boundary', 'parent_child', 'bounded_parent')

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
                i=bisect_right(group,end)-1
                if i>=0 and group[i]>=lower:
                    end=group[i]
                    break
        if text[start:end].strip():
            result.append(Span(start, end))
        if end == n:
            break  # No fully redundant tail after reaching the end.
        target = max(start + 1, end - overlap)
        if boundary and overlap:
            # Align start to a word boundary within the overlap, if possible.
            i=bisect_left(words,target)
            if i<len(words) and words[i]<end:
                target=words[i]
        start = target
    return result


def build_chunks(pages, digest: str, source: str, *, size: int, overlap: int, strategy: str):
    if strategy not in STRATEGIES:
        raise ValueError('unknown experimental strategy')
    if not 0 <= overlap < size:
        raise ValueError('require 0 <= overlap < size')
    if strategy == "bounded_parent":
        return build_bounded_parents(pages,digest,source,size=size,overlap=overlap,parent_size=max(size,1600))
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

def build_bounded_parents(pages,digest,source,*,size,overlap,parent_size=1600):
    """Child windows retain exact offsets; parents are bounded same-page windows.
    Keep v4 ID space separate and do not change production ingestion.
    """
    if not 0<=overlap<size<=parent_size<=12000:
        raise ValueError("invalid parent size")
    rows,parents={},{}
    for page,text in pages:
        children,_=build_chunks([(page,text)],digest,source,size=size,overlap=overlap,strategy="boundary")
        prefix=f"{digest}-bounded-parent-{size}-{overlap}-{parent_size}:{page}"
        for child in children:
            a,b=child["content_start"],child["content_end"]
            # Reuse parent buckets when they fully contain a child.
            start=(a//parent_size)*parent_size
            end=min(len(text),start+parent_size)
            if b>end:
                start=max(0,b-parent_size)
                end=b
            raw=text[start:end]
            left=start+len(raw)-len(raw.lstrip())
            right=start+len(raw.rstrip())
            pid=f"{prefix}:parent:{left}:{right}"
            parents[pid]={"id":pid,"source":source,"page":page,"content":text[left:right],
                          "start":start,"end":end,"content_start":left,"content_end":right}
            cid=f"{prefix}:child:{child['start']}"
            rows[cid]={**child,"id":cid,"parent_id":pid}
    return list(rows.values()),parents

def expand_parents_balanced(selected,indexed,parents,*,max_chars=6000):
    """Reserve selected child evidence first; expand only with remaining budget.
    Return child IDs separately when an expanded parent replaces them.
    """
    if max_chars<1:raise ValueError("invalid budget")
    by_id={r["id"]:r for r in indexed}
    result=[]
    seen=set()
    remaining=max_chars
    for row in selected:
        child=by_id.get(row["id"])
        if not child or child["id"] in seen or len(child["content"])>remaining:
            continue
        seen.add(child["id"])
        result.append({**child,"selected_child_ids":[child["id"]]})
        remaining-=len(child["content"])
    for i,child in enumerate(result):
        if child is None:continue
        parent=parents.get(child.get("parent_id"))
        if not parent:continue
        members=[j for j,row in enumerate(result) if row is not None and row.get("parent_id")==parent["id"]]
        if not members or members[0]!=i:continue
        if any(result[j]["page"]!=parent["page"] or result[j]["source"]!=parent["source"] or
               result[j]["content"] not in parent["content"] for j in members):
            continue
        cost=len(parent["content"])-sum(len(result[j]["content"]) for j in members)
        if cost>remaining:continue
        ids=[result[j]["id"] for j in members]
        result[i]={**parent,"selected_child_ids":ids}
        for j in members[1:]:result[j]=None
        remaining-=cost
    return [r for r in result if r is not None]

def expand_context(selected,indexed,parents,*,max_chars=6000):
    """기존 page-parent 경로는 유지하고 새 bounded-parent ID만 균형 확장한다."""
    if parents and all("-bounded-parent-" in pid for pid in parents):
        return expand_parents_balanced(selected,indexed,parents,max_chars=max_chars)
    return expand_parents(selected,indexed,parents,max_chars=max_chars)
