# AGENTS.md – Ask Mode (Documentation)

## Non-obvious documentation context

- The `backend/` folder IS the entire backend — there is no separate `src/` or `app/` directory.
- "Demo mode" means the LLM is bypassed entirely — `_demo_answer()` in `llm_client.py` is the fallback, not a mock of Granite.
- The knowledge base JSON structure has two levels of nesting: `colleges[].courses[]` with separate sections per course. Exam data is a flat top-level array `entrance_exams[]`.
- `/suggest` and `/compare` both return `ChatResponse` (same schema as `/chat`) — there is no separate response model for them.
- The TF-IDF index has no persistence — it rebuilds from JSON every server restart. There is no cache file.
- Source citations in the UI come from `KBChunk.source_label()` which concatenates `college_name › course_name › section`. A chunk with no college (e.g. exam or general chunk) shows only section.
- IBM Granite model ID must be a valid watsonx.ai model ID — the `GRANITE_MODEL_ID` env var is passed as-is without validation.
