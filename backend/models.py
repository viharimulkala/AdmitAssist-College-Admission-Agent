"""
models.py
---------
Pydantic request and response models for the AdmitAssist API.
"""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


# ── Request models ────────────────────────────────────────────────────────────

class StudentProfile(BaseModel):
    """Optional student context sent alongside a query."""
    name: Optional[str] = Field(None, description="Student's first name")
    marks_12th: Optional[float] = Field(
        None, ge=0, le=100, description="Class 12 aggregate percentage"
    )
    jee_main_percentile: Optional[float] = Field(
        None, ge=0, le=100, description="JEE Main percentile score"
    )
    jee_advanced_rank: Optional[int] = Field(
        None, ge=1, description="JEE Advanced All India Rank (CRL)"
    )
    gate_score: Optional[float] = Field(None, description="GATE score out of 100")
    category: Optional[str] = Field(
        None, description="Reservation category: General / OBC / SC / ST / EWS"
    )
    preferred_course: Optional[str] = Field(
        None, description="e.g. B.Tech CSE, M.Tech AI, B.Com"
    )
    location_preference: Optional[str] = Field(
        None, description="Preferred state/city or 'Any'"
    )
    budget_inr: Optional[int] = Field(
        None, description="Annual fee budget in INR (0 = no limit)"
    )
    college_type_preference: Optional[str] = Field(
        None, description="Government / Private / Any"
    )


class ChatRequest(BaseModel):
    """Single-turn chat query."""
    query: str = Field(..., min_length=3, max_length=1000, description="Student's question")
    profile: Optional[StudentProfile] = Field(None, description="Optional student profile")
    top_k: int = Field(5, ge=1, le=10, description="Number of KB chunks to retrieve")


class CompareRequest(BaseModel):
    """College comparison request."""
    colleges: list[str] = Field(
        ..., min_length=2, max_length=5,
        description="List of college names to compare"
    )
    aspect: str = Field(
        "all",
        description="Comparison aspect: fees / eligibility / deadlines / overview / all"
    )
    profile: Optional[StudentProfile] = Field(None)


class SuggestRequest(BaseModel):
    """Personalised college suggestion request."""
    profile: StudentProfile = Field(..., description="Student profile is required for suggestions")
    query: Optional[str] = Field(
        None,
        description="Optional additional question alongside the profile"
    )


# ── Response models ───────────────────────────────────────────────────────────

class SourceChunk(BaseModel):
    source: str
    section: str
    college_name: str
    course_name: str
    text: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    demo_mode: bool
    disclaimer: str


class HealthResponse(BaseModel):
    status: str
    demo_mode: bool
    kb_chunks_loaded: int
    model_id: str
    disclaimer: str
