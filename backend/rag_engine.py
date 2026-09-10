"""
rag_engine.py
-------------
Retrieval-Augmented Generation (RAG) engine.

Strategy
--------
1.  At startup, build a TF-IDF matrix over all KB chunks.
2.  For each query, compute cosine similarity and return the top-k chunks.
3.  A simple query expander enriches the raw query with synonyms / aliases
    before retrieval (no external NLP library required).

The engine is intentionally dependency-light (only scikit-learn + numpy)
so it runs without GPU or external vector-DB services.  It can be swapped
for a real vector store (e.g. ChromaDB, Milvus) by replacing `retrieve()`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from knowledge_base import KBChunk, get_kb


# ── Query expansion aliases ───────────────────────────────────────────────────
# Maps common student shorthand → expanded terms added to the query.
_ALIASES: dict[str, list[str]] = {
    "cse": ["computer science engineering", "computer science", "CSE"],
    "cs": ["computer science", "CSE"],
    "ece": ["electronics communication engineering", "electronics", "ECE"],
    "ee": ["electrical engineering", "EE"],
    "me": ["mechanical engineering", "ME"],
    "mtech": ["M.Tech", "master of technology", "postgraduate engineering"],
    "btech": ["B.Tech", "bachelor of technology", "undergraduate engineering"],
    "iit": ["Indian Institute of Technology", "IIT"],
    "nit": ["National Institute of Technology", "NIT"],
    "bits": ["BITS Pilani", "Birla Institute"],
    "vit": ["VIT Vellore", "Vellore Institute of Technology"],
    "du": ["Delhi University", "University of Delhi"],
    "jee": ["JEE Main", "JEE Advanced", "Joint Entrance Examination"],
    "gate": ["Graduate Aptitude Test Engineering", "GATE"],
    "fee": ["fees", "annual fees", "tuition", "cost"],
    "fees": ["fee", "annual fees", "tuition", "cost"],
    "eligibility": ["eligibility criteria", "qualification", "marks required", "cutoff"],
    "cutoff": ["cutoff rank", "cutoff marks", "eligibility", "rank required"],
    "deadline": ["deadlines", "last date", "important dates", "application close"],
    "scholarship": ["scholarships", "financial aid", "fee waiver"],
    "obc": ["OBC reservation", "Other Backward Class", "category"],
    "sc": ["SC reservation", "Scheduled Caste", "category"],
    "st": ["ST reservation", "Scheduled Tribe", "category"],
    "ews": ["EWS reservation", "Economically Weaker Section"],
    "general": ["general category", "open category"],
    "seats": ["total seats", "intake", "available seats"],
    "hostel": ["hostel fee", "accommodation", "campus housing"],
    "placement": ["placements", "job placement", "campus placement", "recruiters"],
    "compare": ["comparison", "which is better", "difference between"],
    "private": ["private college", "deemed university", "self-financed"],
    "government": ["government college", "public university", "central university"],
    "location": ["city", "state", "campus location", "where is"],
    "mumbai": ["Bombay", "Maharashtra"],
    "delhi": ["New Delhi", "NCR"],
}


def _expand_query(query: str) -> str:
    """Add expanded terms for known abbreviations in the query."""
    lower = query.lower()
    extra: list[str] = []
    for alias, expansions in _ALIASES.items():
        # match whole word only
        if re.search(r"\b" + re.escape(alias) + r"\b", lower):
            extra.extend(expansions)
    if extra:
        return query + " " + " ".join(extra)
    return query


@dataclass
class RetrievedChunk:
    chunk: KBChunk
    score: float

    def to_dict(self) -> dict:
        return {
            "source": self.chunk.source_label(),
            "section": self.chunk.section,
            "college_name": self.chunk.college_name,
            "course_name": self.chunk.course_name,
            "text": self.chunk.text,
            "score": round(float(self.score), 4),
        }


class RAGEngine:
    """
    TF-IDF based retrieval engine.

    Parameters
    ----------
    top_k :
        Number of chunks to return per query.
    min_score :
        Minimum cosine similarity threshold to include a chunk.
    """

    def __init__(self, top_k: int = 5, min_score: float = 0.05):
        self.top_k = top_k
        self.min_score = min_score
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None
        self._chunks: list[KBChunk] = []
        self._build_index()

    def _build_index(self) -> None:
        kb = get_kb()
        self._chunks = kb.all_chunks()
        corpus = [c.text for c in self._chunks]
        self._vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=1,
            max_df=0.95,
            sublinear_tf=True,
            strip_accents="unicode",
            analyzer="word",
            token_pattern=r"(?u)\b[a-zA-Z0-9₹\+\.%/-]{2,}\b",
        )
        self._matrix = self._vectorizer.fit_transform(corpus)

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        """Return top-k chunks most relevant to the query."""
        k = top_k or self.top_k
        expanded = _expand_query(query)
        q_vec = self._vectorizer.transform([expanded])
        scores = cosine_similarity(q_vec, self._matrix).flatten()

        # Get top indices
        top_indices = np.argsort(scores)[::-1][:k * 3]  # over-fetch, then filter

        results: list[RetrievedChunk] = []
        seen_colleges: set[str] = set()  # light diversity: avoid same college 3+ times
        for i in top_indices:
            sc = float(scores[i])
            if sc < self.min_score:
                continue
            chunk = self._chunks[i]
            college_count = sum(1 for r in results if r.chunk.college_id == chunk.college_id)
            if college_count >= 3:
                continue
            results.append(RetrievedChunk(chunk=chunk, score=sc))
            if len(results) >= k:
                break

        return results

    def retrieve_for_comparison(
        self,
        college_names: list[str],
        aspect: str = "overview",
    ) -> list[RetrievedChunk]:
        """Retrieve chunks for a specific list of colleges and aspect."""
        # Map UI aspect labels to the sections/keywords that contain that data
        _ASPECT_SECTIONS: dict[str, list[str]] = {
            "fees":        ["overview"],          # fee data lives in overview chunks
            "eligibility": ["eligibility"],
            "deadlines":   ["deadlines"],
            "application": ["application"],
            "overview":    ["college_overview", "overview"],
            "all":         [],                    # empty means accept any section
        }
        allowed_sections = _ASPECT_SECTIONS.get(aspect.lower(), [])

        results: list[RetrievedChunk] = []
        for chunk in self._chunks:
            name_match = any(
                cn.lower() in chunk.college_name.lower() or chunk.college_name.lower() in cn.lower()
                for cn in college_names
            )
            if not name_match:
                continue
            if not allowed_sections:
                # "all" aspect – include every chunk for matched colleges
                results.append(RetrievedChunk(chunk=chunk, score=1.0))
            elif chunk.section.lower() in allowed_sections:
                results.append(RetrievedChunk(chunk=chunk, score=1.0))
        return results


# Singleton
_engine_instance: RAGEngine | None = None


def get_engine() -> RAGEngine:
    global _engine_instance
    if _engine_instance is None:
        _engine_instance = RAGEngine()
    return _engine_instance
