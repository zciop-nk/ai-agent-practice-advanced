# v6 document / agent / UX scope

Implemented in this batch:
- Experimental chunk offsets now distinguish raw window vs exact trimmed content; page coverage report detects missing non-whitespace characters.
- Unique contiguous native PDF line matches, separate boxes, ambiguous/parallel matches withheld. No full table reconstruction or image interpretation.
- Local byte hash verification against source manifest, not storage existence.
- Agent uses shared signed quantity/condition checks; truncated structured model output rejected. Existing ledger, cancellation and resume retained.
- Read-only fixed synthetic five-policy retrieval evaluation endpoint and responsive UI cards, development-only eligibility, explicit cancel-wait semantics, no server cancellation claim.
- Dropdown viewport clamping, synthetic library retry dependency, browser regression extension.

Not done: actual private PDF parsing/geometry and provenance upload, full PDF viewer with authenticated original bytes, table/cell reconstruction, Agent live failure/latency tests, visual inspection of all menus, true semantic verification, actual DB benchmarking, production deployment. Existing original 124-item checklist has not been recovered; these are implementation batches, not a claim of 124/124 completion.

Additional batch: browser-local original PDF selection and SHA-256 identity check for legacy chunk IDs; matched page links only. No upload/storage access or invented geometric highlight. RAG result-wait cancellation uses AbortController and explicitly does not promise server or billing cancellation. Theme-token material notice and retrieval diagnostics. Browser fixture covers wrong/matching file hash; Node tests cover source ID/page matching and byte digest.

Further experimental offline document work: bounded same-page parent windows with exact offsets and balanced expansion reserving selected child evidence first; rectangular grid proposal preserves native indices and always requires manual classification (table vs columns). Production ingestion unchanged. AGENT_STRICT_CITATION_MARKUP=1 enables LIVE-only optional hidden-citation guard; existing recovery budget remains unchanged. NLI integration into Agent still pending cross-PR integration.

Document UI now exposes authenticated read-only version history through existing document status endpoint. Registration mutation/activation policy unchanged. Retrieval evaluation UI exposes metric-derived diagnostic symptoms and suggested checks, not proven root causes. Shared theme tokens and narrow-screen wrapping applied; full visual redesign and actual version lookup still require local review.
