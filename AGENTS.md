# AGENTS.md

This file provides guidance to agents when working with code in this repository.

---

## Stack

- **Backend**: Python 3.10+ · FastAPI · uvicorn · scikit-learn (TF-IDF RAG) · pydantic v2
- **LLM**: IBM Granite via `ibm-watsonx-ai` SDK (watsonx.ai)
- **Frontend**: Vanilla HTML/CSS/JS (no framework, no bundler)
- **KB**: `data/college_kb.json` (single JSON → chunked at runtime)

---

## Commands

```bash
# Install
pip install -r requirements.txt

# Run backend (from project root)
python backend/main.py
# OR
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# Serve frontend
python -m http.server 3000 --directory frontend

# API docs (after starting backend)
open http://localhost:8000/docs
```

---

## Architecture – non-obvious details

- **`backend/` is NOT a package** — no `__init__.py`. Run `python backend/main.py` from project root. Imports inside backend files are relative (no `backend.` prefix).
- **Singletons**: `get_kb()` and `get_engine()` in `knowledge_base.py` / `rag_engine.py` return module-level singletons. The TF-IDF index is built once at startup via FastAPI `lifespan`.
- **Demo mode**: Activated when `WATSONX_API_KEY` or `WATSONX_PROJECT_ID` env vars are empty. `llm_client.py` falls back to `_demo_answer()` which directly summarises retrieved chunks. The `/` health endpoint exposes `demo_mode: bool`.
- **`DEMO_MODE`** is a module-level constant in `llm_client.py` evaluated at import time — changing `.env` requires restarting the server.
- **RAG retrieval**: TF-IDF with `ngram_range=(1,2)`, diversity cap of max 3 chunks per college. Over-fetches `top_k * 3` then filters. Minimum score threshold = `0.05`.
- **Query expansion**: `_ALIASES` dict in `rag_engine.py` maps abbreviations (cse, nit, jee…) to full terms appended to the raw query — no external NLP needed.

---

## Knowledge Base (`data/college_kb.json`)

- Schema: `colleges[]` → `courses[]` → `eligibility`, `application`, `deadlines`; plus `entrance_exams[]`, `general_info`.
- Chunking in `knowledge_base.py`: each course produces up to 4 chunks (overview, eligibility, application, deadlines). College overview = 1 chunk. Exams = 1 chunk each.
- Adding data: add to the JSON → restart backend (index rebuilds automatically).
- `KBChunk.source_label()` drives the source citations displayed in UI.

---

## IBM Granite / watsonx.ai

- SDK: `ibm-watsonx-ai` — uses `ModelInference` class, not the older `ibm-watson` SDK.
- Credentials: `Credentials(url=..., api_key=...)` + `project_id` passed to `ModelInference`.
- Low temperature (`0.1`) is intentional — keeps answers factual.
- Stop sequences prevent the model from generating a second Q&A turn.
- To switch model: set `GRANITE_MODEL_ID` in `.env` (e.g. `ibm/granite-3-8b-instruct`).

---

## Code Conventions

- **Pydantic v2** — use `.model_dump(exclude_none=True)`, not `.dict()`.
- All backend response types are `ChatResponse` (reused for `/chat`, `/compare`, `/suggest`).
- Frontend API calls go through `callAPI()` in `app.js` — add new features there.
- `renderMarkdown()` in `app.js` is a minimal custom renderer (no marked.js) — supports bold, italic, code, lists, headers, `---`. Keep it simple.
- CORS is `allow_origins=["*"]` for dev — restrict before production deployment.

---

## Critical constraints

- **Never invent admission data** — the system prompt in `llm_client.py` enforces this; preserve it in any modifications.
- **All sample data must be labelled** — KB entries use `(SAMPLE)` markers. Preserve these in any KB edits.
- The `data/college_kb.json` disclaimer field is surfaced in every API response as `disclaimer` — do not remove it.
