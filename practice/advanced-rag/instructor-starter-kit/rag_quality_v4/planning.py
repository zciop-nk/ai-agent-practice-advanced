"""Conservative, bounded Korean query planning. No corpus or gold-case knowledge."""
from __future__ import annotations
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Task:
    query: str

def plan(question: str, max_parts: int = 3) -> list[Task]:
    if not 1 <= max_parts <= 3:
        raise ValueError("max_parts must be 1..3")
    q = question.strip()
    if not q or len(q) > 1000:
        raise ValueError("question must be 1..1000 characters")
    # Explicit parallel subjects: keep the same predicate for both.
    m = re.fullmatch(r"(.+?)(?:과|와)\s+(.+?)의\s+(.+?(?:비교|각각).*)", q)
    if m and max_parts >= 2:
        a, b, tail = m.groups()
        tail = re.sub(r"(?:비교해\s*줘|비교해주세요|비교해\s*주세요|각각\s*알려줘)[.?!]?$", "알려줘", tail)
        return [Task(f"{a}의 {tail}"), Task(f"{b}의 {tail}")]
    # Shared subject and two requested attributes.
    m = re.fullmatch(r"(.+?)의\s+(.+?)(?:과|와)\s+(.+?)\s*(?:알려줘|알려주세요|설명해\s*줘)[.?!]?", q)
    if m and max_parts >= 2:
        subject, a, b = m.groups()
        return [Task(f"{subject}의 {a} 알려줘"), Task(f"{subject}의 {b} 알려줘")]
    # Explicit independent clauses. Keep conjugated ending and do not drop later parts.
    parts = re.split(r"(?<=[?？])\s+|(?<=[가-힣])(?:,\s*|\s+그리고\s+)(?=\S)", q)
    parts = [p.strip(" ,") for p in parts if p.strip(" ,")]
    if len(parts) < 2 or any(len(re.sub(r"\s", "", p)) < 4 for p in parts):
        return [Task(q)]
    subject = re.match(r"^(.{1,40}?)의\s+", parts[0])
    if subject:
        # Retain the explicit subject on later clauses when no subject is expressed.
        for i in range(1, len(parts)):
            # Explicit new subjects (including codes) must not inherit another subject.
            from scripts.personal_lexical import exact_terms
            if ("의 " not in parts[i] and not parts[i-1].endswith(("?", "？"))
                and not exact_terms(parts[i]) and not re.match(r"^\S+(?:은|는|이|가)\s+",parts[i])):
                parts[i] = subject.group(1) + "의 " + parts[i]
    if len(parts) > max_parts:
        parts = parts[:max_parts-1] + [", ".join(parts[max_parts-1:])]
    return [Task(p) for p in parts]
