"""Run only local parser, local embeddings and existing offline retriever.
Usage: python -m rag_quality_v4.benchmark --pdf PATH --report PATH.json
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import time
from pathlib import Path
from .cases import CASES, FACT_QUESTION_OVERRIDES, PDF_SHA256
from .chunking import build_chunks, expand_context, contained_tails


def norm(s):
    return re.sub(r'[\W_]+', '', s.casefold())


def contains(rows, page, phrase):
    return any(r['page'] == page and norm(phrase) in norm(r['content']) for r in rows)


def evaluate(rows, parents, strategy, context_budget):
    from agentic.retrieval import (LocalHashEmbeddings, LocalSearchBackend,
        HybridRetriever, doc_to_candidate, select_final)
    # Existing retriever strips extra metadata; resolve original rows by ID.
    emb = LocalHashEmbeddings()
    backend = LocalSearchBackend(rows, emb)
    retriever = HybridRetriever(backend=backend, embeddings=emb, strategy=strategy, k=8)
    from langsmith import tracing_context
    def retrieve(q):
        with tracing_context(enabled=False):
            candidates = [doc_to_candidate(d) for d in retriever.invoke(q)]
        return candidates[:4] if strategy == 'baseline' else select_final([candidates])
    hit1 = hit4 = all_pages = positive = 0
    fact_total = preserved = found = expanded_found = complete = expanded_complete = 0
    negative, missing = [], []
    selected_chars = context_chars = 0
    t0 = time.perf_counter()
    searches = 0
    for qid, q, gold, facts in CASES:
        selected = retrieve(q); searches += 1
        context = expand_context(selected, rows, parents, max_chars=context_budget) if parents else selected
        selected_chars += sum(len(r['content']) for r in selected)
        context_chars += sum(len(r['content']) for r in context)
        pages = [r['page'] for r in selected]
        if gold:
            positive += 1
            hit1 += bool(pages and pages[0] in gold)
            hit4 += bool(set(pages) & set(gold))
            all_pages += set(gold).issubset(pages)
        else:
            negative.append({'id':qid, 'selected':len(selected)})
        if facts:
            if qid in FACT_QUESTION_OVERRIDES:
                selected = retrieve(FACT_QUESTION_OVERRIDES[qid]); searches += 1
                context = expand_context(selected, rows, parents, max_chars=context_budget) if parents else selected
            ok = expanded_ok = 0
            for page, phrase in facts:
                fact_total += 1
                available = contains(rows, page, phrase)
                hit = contains(selected, page, phrase)
                expanded_hit = contains(context, page, phrase)
                preserved += available; found += hit; expanded_found += expanded_hit
                ok += hit; expanded_ok += expanded_hit
                if not hit:
                    missing.append({'id':qid, 'fact':phrase, 'stage':'RETRIEVAL' if available else 'PARSING_OR_CHUNKING', 'recovered_in_context':expanded_hit})
            complete += ok == len(facts); expanded_complete += expanded_ok == len(facts)
    return dict(strategy=strategy, queries=len(CASES), search_calls=searches,
                positive_questions=positive, page_hit_at_1=round(hit1/positive,3),
                page_hit_at_4=round(hit4/positive,3), all_gold_pages_at_4=round(all_pages/positive,3),
                facts=fact_total, preserved=preserved, retrieved=found, context_facts=expanded_found,
                complete_questions=complete, context_complete_questions=expanded_complete,
                fact_questions=sum(bool(c[3]) for c in CASES), negative_questions=negative,
                missing=missing, mean_selected_chars=round(selected_chars/len(CASES),1),
                mean_context_chars=round(context_chars/len(CASES),1), elapsed_seconds=round(time.perf_counter()-t0,4))


def main(argv=None):
    from scripts.pdf_engine import validate_pdf
    from scripts.pdf_parsers import select_parser
    from scripts.pdf_quality import chunk_pages, gate_decision, Thresholds
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--context-budget', type=int, default=6000)
    args = parser.parse_args(argv)
    if args.context_budget < 1 or args.report.suffix.lower() != '.json' or args.report.exists() or args.report.resolve() == args.pdf.resolve():
        parser.error('new .json report path and positive context budget required')
    digest = hashlib.sha256(validate_pdf(args.pdf)).hexdigest()
    if digest != PDF_SHA256:
        parser.error('PDF hash does not match the approved local benchmark file; gold questions are document-specific')
    selection = select_parser(args.pdf, 'auto', 'ko', Thresholds())
    if selection.chosen is None or selection.chosen.status != 'PASS':
        print('BLOCKED: document quality is not PASS'); return 1
    chosen = selection.chosen
    pages = [(p.page,p.text) for p in chosen.result.pages]
    configs = [('legacy', s, o) for s,o in [(1000,200),(800,160),(600,120),(400,80),(300,60)]]
    configs += [('fixed',800,160),('fixed',400,80),('boundary',400,80),('boundary',300,60),('parent_child',400,80),('parent_child',300,60),('bounded_parent',400,80),('bounded_parent',300,60)]
    results = []
    for name,size,overlap in configs:
        if name == 'legacy':
            rows,parents = chunk_pages(pages,digest,args.pdf.name,size,size-overlap),{}
        else:
            rows,parents = build_chunks(pages,digest,args.pdf.name,size=size,overlap=overlap,strategy=name)
        decision = gate_decision(chosen.status,rows,'ko')
        parent_gate = gate_decision(chosen.status,list(parents.values()),'ko') if parents else None
        config = dict(chunk_strategy=name,size=size,overlap=overlap,chunks=len(rows),parents=len(parents),contained_tails=contained_tails(rows),quality=decision.status,parent_quality=parent_gate.status if parent_gate else None)
        if not decision.allowed or (parent_gate and not parent_gate.allowed):
            result = {**config,'blocked':True}; results.append(result); print(json.dumps(result,ensure_ascii=False)); continue
        for strategy in ('baseline','hybrid'):
            result = {**config,**evaluate(rows,parents,strategy,args.context_budget)}
            results.append(result)
            print(json.dumps({k:v for k,v in result.items() if k != 'missing'},ensure_ascii=False))
    report = dict(schema='rag-quality-v4.1',pdf_sha256=digest,parser=chosen.parser,parser_version=chosen.version,
                  layout_notes=[f'p{p.page}:{n}' for p in chosen.result.pages for n in p.notes],
                  context_budget=args.context_budget,external_api_calls=0,db_writes=0,
                  limitations=['single development PDF','local hash embeddings, not semantic embeddings','literal phrase coverage, not answer correctness','E15 document-wide question excluded from retrieval benchmark','legacy parents are page-level; bounded parents use same-page character windows, not layout semantics'],results=results)
    args.report.parent.mkdir(parents=True,exist_ok=True)
    with args.report.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
    print('REPORT:',args.report)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
