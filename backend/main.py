"""
main.py
-------
FastAPI backend for AdmitAssist – College Admission Agent (RAG Based).

Endpoints
---------
GET  /                  - Health check
POST /chat              - Single-turn question answering
POST /compare           - Compare multiple colleges side-by-side
POST /suggest           - Personalised suggestions based on student profile

CORS is enabled for local frontend development (React, vanilla HTML, etc.).
"""

from __future__ import annotations

import logging
import os
import sys
from contextlib import asynccontextmanager

# Load .env BEFORE any module that reads env vars at import time (e.g. llm_client.py).
# This must happen before the local imports below.
from dotenv import load_dotenv
_env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
load_dotenv(_env_path)

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from knowledge_base import get_kb
from rag_engine import get_engine
from llm_client import generate_answer, is_demo_mode, GRANITE_MODEL_ID
from models import (
    ChatRequest,
    ChatResponse,
    CompareRequest,
    HealthResponse,
    SourceChunk,
    SuggestRequest,
)


logging.basicConfig(
    stream=sys.stdout,
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("admitassist")


# ── Lifespan context (pre-load KB and RAG engine) ──────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """On startup: load KB + RAG engine; on shutdown: cleanup if needed."""
    logger.info("AdmitAssist startup: loading knowledge base and RAG engine...")
    _ = get_kb()       # singleton, loads JSON
    _ = get_engine()   # singleton, builds TF-IDF index
    logger.info("AdmitAssist ready ✓")
    yield
    logger.info("AdmitAssist shutting down")


# ── FastAPI app ────────────────────────────────────────────────────────────────

app = FastAPI(
    title="AdmitAssist API",
    description=(
        "RAG-based College Admission Assistant. "
        "Retrieves admission info from a knowledge base and generates grounded answers via IBM Granite."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS: allow frontend from any origin during development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],      # For production, restrict to your frontend's domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Helpers ────────────────────────────────────────────────────────────────────

def _make_source_chunks(retrieved: list) -> list[SourceChunk]:
    return [SourceChunk(**rc.to_dict()) for rc in retrieved]


def _get_disclaimer() -> str:
    kb = get_kb()
    return kb.disclaimer or "⚠️ SAMPLE DATA – Verify from official sources."


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.get("/", response_model=HealthResponse)
def health_check():
    """Health check endpoint with KB status."""
    kb = get_kb()
    return HealthResponse(
        status="healthy",
        demo_mode=is_demo_mode(),
        kb_chunks_loaded=len(kb.all_chunks()),
        model_id=GRANITE_MODEL_ID if not is_demo_mode() else "demo-fallback",
        disclaimer=_get_disclaimer(),
    )


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    """
    Single-turn question answering.

    Process
    -------
    1. Expand and retrieve top-k chunks from knowledge base (RAG retrieval).
    2. Generate a grounded answer using IBM Granite LLM or fallback.
    3. Return answer + sources.
    """
    logger.info(f"Chat query: {req.query[:80]}...")
    engine = get_engine()

    # Retrieve
    chunks = engine.retrieve(req.query, top_k=req.top_k)
    if not chunks:
        return ChatResponse(
            answer=(
                "I couldn't find relevant information in my knowledge base for your question. "
                "Please try rephrasing or ask about specific colleges, courses, exams, or fees."
            ),
            sources=[],
            demo_mode=is_demo_mode(),
            disclaimer=_get_disclaimer(),
        )

    # Generate
    profile_dict = req.profile.model_dump(exclude_none=True) if req.profile else None
    answer = generate_answer(req.query, chunks, profile_dict)

    return ChatResponse(
        answer=answer,
        sources=_make_source_chunks(chunks),
        demo_mode=is_demo_mode(),
        disclaimer=_get_disclaimer(),
    )


@app.post("/compare", response_model=ChatResponse)
def compare_colleges(req: CompareRequest):
    """
    Compare multiple colleges.

    Retrieves relevant chunks for each specified college + aspect,
    then asks the LLM (or fallback) to create a structured comparison.
    """
    logger.info(f"Compare request: {req.colleges} | aspect={req.aspect}")
    engine = get_engine()

    chunks = engine.retrieve_for_comparison(req.colleges, req.aspect)

    if not chunks:
        return ChatResponse(
            answer=(
                f"I couldn't find sufficient information to compare {', '.join(req.colleges)}. "
                "Please check the college names or try again."
            ),
            sources=[],
            demo_mode=is_demo_mode(),
            disclaimer=_get_disclaimer(),
        )

    # Build a comparison-focused query
    comparison_query = (
        f"Compare the following colleges regarding {req.aspect}: {', '.join(req.colleges)}. "
        "Present the comparison in a clear, structured format."
    )

    profile_dict = req.profile.model_dump(exclude_none=True) if req.profile else None
    answer = generate_answer(comparison_query, chunks, profile_dict)

    return ChatResponse(
        answer=answer,
        sources=_make_source_chunks(chunks),
        demo_mode=is_demo_mode(),
        disclaimer=_get_disclaimer(),
    )


@app.post("/suggest", response_model=ChatResponse)
def suggest_colleges(req: SuggestRequest):
    """
    Personalised college/course suggestions.

    Uses the student profile to build a targeted query,
    retrieves matching colleges, and generates recommendations.
    """
    profile = req.profile
    logger.info(f"Suggest request for profile: {profile.model_dump(exclude_none=True)}")

    # Build a profile-aware query
    query_parts: list[str] = []
    if profile.preferred_course:
        query_parts.append(f"course in {profile.preferred_course}")
    if profile.location_preference:
        query_parts.append(f"colleges in {profile.location_preference}")
    if profile.budget_inr:
        query_parts.append(f"annual fees under ₹{profile.budget_inr:,}")
    if profile.college_type_preference and profile.college_type_preference.lower() != "any":
        query_parts.append(f"{profile.college_type_preference} colleges")
    if profile.category:
        query_parts.append(f"reservation category {profile.category}")

    # JEE / eligibility filters
    if profile.jee_main_percentile:
        query_parts.append(f"JEE Main percentile {profile.jee_main_percentile}")
    if profile.jee_advanced_rank:
        query_parts.append(f"JEE Advanced rank {profile.jee_advanced_rank}")

    if not query_parts:
        query_parts.append("suggest good engineering colleges")

    suggest_query = (
        "Based on the student profile, suggest suitable colleges and courses. "
        + " ".join(query_parts)
    )

    if req.query:
        suggest_query += f" Also answer: {req.query}"

    engine = get_engine()
    chunks = engine.retrieve(suggest_query, top_k=8)  # over-fetch for suggestions

    if not chunks:
        return ChatResponse(
            answer=(
                "I couldn't find colleges matching your profile in the knowledge base. "
                "Try expanding your preferences or check official admission portals."
            ),
            sources=[],
            demo_mode=is_demo_mode(),
            disclaimer=_get_disclaimer(),
        )

    profile_dict = profile.model_dump(exclude_none=True)
    answer = generate_answer(suggest_query, chunks, profile_dict)

    return ChatResponse(
        answer=answer,
        sources=_make_source_chunks(chunks),
        demo_mode=is_demo_mode(),
        disclaimer=_get_disclaimer(),
    )


# ── Run server ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # auto-reload on code changes during dev
        log_level="info",
    )
