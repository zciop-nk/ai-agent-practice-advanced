# WP-A | RAG quality v4.1 — offline development package

Existing branch: `fix/result-layout-and-workflow` (baseline `f98a58c`).
Extract this ZIP into `practice/advanced-rag/instructor-starter-kit`. It creates only the new `rag_quality_v4/` directory. Do not overwrite an existing directory. No new branch, dependency installation, commit, push, or Vercel deployment is necessary.

## Run in terminal B (active .venv)

```powershell
python -m unittest -v rag_quality_v4.test_chunking
$report = "C:\temp\rag-quality-v4-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
python -m rag_quality_v4.benchmark --pdf "C:\temp\안전대_웹용.pdf" --report $report
& C:\dev\rag-pytest-local.ps1
```

The benchmark reuses the original parser selection, original legacy chunking, quality gate and `agentic.retrieval` local search. It adds fixed windows without redundant tails, paragraph/sentence/line/word boundary heuristics, and page-parent context expansion. It repeats 5 original configs and tests 6 new configs, each with vector baseline and hybrid; for each, 15 page-retrieval questions and 17 exact-string fact checks across 6 questions. The fact benchmark uses a separate E07 wording where necessary. Output includes negative-question selected counts, missing facts, chunk and context sizes, contained tails, layout notes, and timing. E15 is not a retrieval question and is excluded. A matching PDF SHA is required. Existing quality WARN/FAIL is not bypassed. Parent expansion is restricted to selected child pages and capped at 6000 characters by default. Report is created only at a new JSON path.

## Limits

This is an additive local candidate implementation, not a change to the production ingestion or API path. Parent is page-level, not semantic section or geometric PDF layout. Boundary selection is heuristic, not semantic embeddings. Source offsets are in the parser's extracted text, not PDF coordinates. Layout flags are reported, not automatically corrected. Existing parser text and service UI remain unchanged. No real data embedding API, database write, model generation, or external tracing is invoked by this module. Do not use development gold answers for actual safety decisions. Production integration, versioned metadata and layout reconstruction remain later work. Tests included here are 11 isolated unit tests; the full local environment benchmark and existing regression suite must be run in the user's repository.
