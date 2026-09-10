"""
llm_client.py
-------------
IBM Granite LLM integration via IBM watsonx.ai.

Architecture
------------
- Uses ibm-watsonx-ai SDK (IBM's official Python client).
- Falls back to a simple rule-based answer composer when watsonx
  credentials are not configured, so the app works for demo purposes
  without API keys.
- The prompt template instructs Granite to answer ONLY from the
  provided context and cite sources, never invent admission info.
"""

from __future__ import annotations

import os
import textwrap
from typing import Any

from rag_engine import RetrievedChunk


# ── Configuration ─────────────────────────────────────────────────────────────
WATSONX_API_KEY = os.getenv("WATSONX_API_KEY", "")
WATSONX_URL = os.getenv("WATSONX_URL", "https://us-south.ml.cloud.ibm.com")
WATSONX_PROJECT_ID = os.getenv("WATSONX_PROJECT_ID", "")

# IBM Granite model ID on watsonx.ai
# Default: # Default: ibm/granite-4-h-small
GRANITE_MODEL_ID = os.getenv(
    "GRANITE_MODEL_ID",
    "ibm/granite-4-h-small",
)

DEMO_MODE = not (WATSONX_API_KEY and WATSONX_PROJECT_ID)


# ── Prompt builder ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are AdmitAssist, a helpful and honest college admission counsellor for Indian students.

STRICT RULES you must always follow:
1. Answer ONLY based on the provided CONTEXT passages. Do NOT invent, guess, or hallucinate any admission data.
2. If the answer is not in the context, say clearly: "I don't have that specific information in my knowledge base. Please check the official college/exam website."
3. Always mention that the data is SAMPLE/DEMO data and students must verify from official sources.
4. When giving fees, ranks, or scores, always add "(SAMPLE – verify officially)".
5. Be concise, friendly, and student-focused.
6. If comparing colleges, use a structured format.
7. Never make promises about admission chances.
"""

def _build_context_block(chunks: list[RetrievedChunk]) -> str:
    lines = []
    for i, rc in enumerate(chunks, 1):
        lines.append(f"[Source {i}: {rc.chunk.source_label()}]")
        lines.append(rc.chunk.text)
        lines.append("")
    return "\n".join(lines)


def _build_prompt(
    query: str,
    context: str,
    student_profile: dict[str, Any] | None = None,
) -> str:
    profile_block = ""
    if student_profile:
        profile_parts = []
        if student_profile.get("name"):
            profile_parts.append(f"Student name: {student_profile['name']}")
        if student_profile.get("marks_12th"):
            profile_parts.append(f"Class 12 marks: {student_profile['marks_12th']}%")
        if student_profile.get("jee_main_percentile"):
            profile_parts.append(f"JEE Main percentile: {student_profile['jee_main_percentile']}")
        if student_profile.get("jee_advanced_rank"):
            profile_parts.append(f"JEE Advanced rank: {student_profile['jee_advanced_rank']}")
        if student_profile.get("category"):
            profile_parts.append(f"Category: {student_profile['category']}")
        if student_profile.get("preferred_course"):
            profile_parts.append(f"Preferred course: {student_profile['preferred_course']}")
        if student_profile.get("location_preference"):
            profile_parts.append(f"Location preference: {student_profile['location_preference']}")
        if student_profile.get("budget_inr"):
            profile_parts.append(f"Annual fee budget: ₹{student_profile['budget_inr']:,}")
        if profile_parts:
            profile_block = "STUDENT PROFILE:\n" + "\n".join(profile_parts) + "\n\n"

    prompt = textwrap.dedent(f"""
        {SYSTEM_PROMPT}

        {profile_block}CONTEXT (retrieved from knowledge base):
        {context}

        STUDENT QUESTION: {query}

        ANSWER (based only on the above context):
    """).strip()
    return prompt


# ── IBM watsonx.ai client ──────────────────────────────────────────────────────

def _call_watsonx(prompt: str) -> str:
    """Call IBM watsonx.ai Granite model and return the generated text."""
    try:
        from ibm_watsonx_ai import Credentials
        from ibm_watsonx_ai.foundation_models import ModelInference
        from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
    except ImportError as e:
        raise RuntimeError(
            "ibm-watsonx-ai package not installed. Run: pip install ibm-watsonx-ai"
        ) from e

    credentials = Credentials(
        url=WATSONX_URL,
        api_key=WATSONX_API_KEY,
    )

    params = {
        GenParams.MAX_NEW_TOKENS: 800,
        GenParams.MIN_NEW_TOKENS: 20,
        GenParams.TEMPERATURE: 0.1,      # low temperature = factual, consistent
        GenParams.TOP_P: 0.9,
        GenParams.REPETITION_PENALTY: 1.1,
        # Stop sequences: prevent model from generating a second Q&A turn
        GenParams.STOP_SEQUENCES: ["STUDENT QUESTION:", "CONTEXT:", "\nQuestion:", "\n###"],
    }

    model = ModelInference(
        model_id=GRANITE_MODEL_ID,
        credentials=credentials,
        project_id=WATSONX_PROJECT_ID,
        params=params,
    )

    response = model.generate_text(prompt=prompt)
    return response.strip()


# ── Demo fallback (no API key needed) ─────────────────────────────────────────

def _demo_answer(
    query: str,
    chunks: list[RetrievedChunk],
    student_profile: dict[str, Any] | None = None,
) -> str:
    """
    Rule-based answer composer for demo mode.
    Summarises retrieved chunks into a readable answer without an LLM.
    """
    if not chunks:
        return (
            "⚠️ I couldn't find relevant information in my knowledge base for your query. "
            "Please try rephrasing, or check official college websites directly.\n\n"
            "_Note: Running in demo mode (no IBM watsonx API key configured)._"
        )

    lines: list[str] = []
    lines.append("📚 **Based on the AdmitAssist knowledge base (SAMPLE DATA):**\n")

    # Group by college
    seen: set[str] = set()
    for rc in chunks:
        label = rc.chunk.source_label()
        if label not in seen:
            seen.add(label)
            lines.append(f"**{label}**")
            # Truncate long texts
            text = rc.chunk.text
            if len(text) > 500:
                text = text[:500] + "…"
            lines.append(text)
            lines.append("")

    lines.append("---")
    lines.append(
        "⚠️ **IMPORTANT**: All data above is SAMPLE/DEMO data. "
        "Always verify fees, cutoffs, deadlines, and eligibility from **official college websites** "
        "and admission portals before making any decisions."
    )

    if DEMO_MODE:
        lines.append(
            "\n_🤖 Running in demo mode. Configure `WATSONX_API_KEY` and `WATSONX_PROJECT_ID` "
            "in `.env` to enable IBM Granite LLM for intelligent answers._"
        )

    return "\n".join(lines)


# ── Public interface ───────────────────────────────────────────────────────────

def generate_answer(
    query: str,
    chunks: list[RetrievedChunk],
    student_profile: dict[str, Any] | None = None,
) -> str:
    """
    Generate a grounded answer using retrieved chunks.
    Uses IBM Granite via watsonx.ai if configured, else demo fallback.
    """
    if DEMO_MODE:
        return _demo_answer(query, chunks, student_profile)

    context = _build_context_block(chunks)
    prompt = _build_prompt(query, context, student_profile)

    try:
        answer = _call_watsonx(prompt)
        # Append source list
        if chunks:
            sources = "\n".join(
                f"  {i}. {rc.chunk.source_label()}"
                for i, rc in enumerate(chunks, 1)
            )
            answer += f"\n\n**Sources retrieved from knowledge base:**\n{sources}"
        answer += (
            "\n\n⚠️ *All data is SAMPLE. Verify from official sources before applying.*"
        )
        return answer
    except Exception as exc:
        # Graceful degradation
        fallback = _demo_answer(query, chunks, student_profile)
        fallback += f"\n\n_[LLM error: {exc}]_"
        return fallback


def is_demo_mode() -> bool:
    return DEMO_MODE
