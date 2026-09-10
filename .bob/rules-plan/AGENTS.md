# AGENTS.md – Plan Mode (Architecture)

## Non-obvious architectural constraints

- **Stateless retrieval**: `RAGEngine` and `KnowledgeBase` are stateless after init — safe for concurrent requests. Do not add mutable state without thread-safety.
- **No vector DB**: Retrieval is pure TF-IDF (scikit-learn in-memory). Swapping to ChromaDB/Milvus requires replacing only `RAGEngine.retrieve()` and `RAGEngine._build_index()` — the rest of the chain is unchanged.
- **Single JSON KB**: `data/college_kb.json` is the sole knowledge source. There is no database. For real deployment, replace the JSON loader in `knowledge_base.py` with a document parser (PDF, HTML) and keep the `KBChunk` output interface.
- **Prompt is the safety layer**: The `SYSTEM_PROMPT` string in `llm_client.py` is the only thing preventing the LLM from hallucinating. In demo mode this is bypassed — demo answers are strictly from retrieved chunk text only.
- **API is single-turn only**: There is no conversation history/session management. Each `/chat` call is independent. Adding multi-turn requires adding a session store and modifying the prompt builder.
- **Frontend is fully decoupled**: The HTML/JS frontend communicates only via the REST API. It can be replaced with React, Vue, or a mobile app without touching the backend.
- **Knowledge base is append-only safe**: The JSON structure supports adding colleges/courses without breaking existing chunk IDs (IDs are built from college `id` field + course name). Renaming a college `id` breaks existing chunk references.
