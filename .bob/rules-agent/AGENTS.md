# AGENTS.md – Agent Mode (Coding)

## Non-obvious coding rules

- `backend/` has no `__init__.py` — imports inside backend files are unqualified (`from knowledge_base import ...` not `from backend.knowledge_base import ...`). Running as `python backend/main.py` from project root adds `backend/` to `sys.path` via uvicorn.
- Singletons `get_kb()` / `get_engine()` are built at startup via FastAPI `lifespan` — adding a new endpoint does NOT need to re-initialise them.
- `DEMO_MODE` in `llm_client.py` is evaluated at import time from env vars — any test that patches env vars must do so before importing the module.
- Adding a new KB section: add to `college_kb.json` schema → add a `_chunk_*` function in `knowledge_base.py` → call it in `KnowledgeBase._load()`. The RAG engine picks it up automatically on next startup.
- Pydantic v2 only — use `.model_dump()`, `model_validate()`, `Field(...)`. No `.dict()` or `.parse_obj()`.
- Frontend uses no bundler — edit `frontend/app.js` and `frontend/style.css` directly. No npm needed.
- `renderMarkdown()` in `app.js` is hand-rolled — do not replace with marked.js without updating CSP.
- CORS is `*` — intentional for local dev. Do not change for demo purposes.
