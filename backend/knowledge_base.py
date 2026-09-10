"""
knowledge_base.py
-----------------
Loads the college knowledge base JSON and flattens it into
searchable text chunks. Each chunk carries metadata so that
retrieved passages can be shown as source references.
"""

import json
import os
from dataclasses import dataclass, field
from typing import Any


KB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "college_kb.json")


@dataclass
class KBChunk:
    """A single text chunk from the knowledge base with metadata."""
    chunk_id: str
    text: str
    college_id: str = ""
    college_name: str = ""
    course_name: str = ""
    section: str = ""          # e.g., "eligibility", "fees", "deadlines", "exam"
    metadata: dict = field(default_factory=dict)

    def source_label(self) -> str:
        parts = []
        if self.college_name:
            parts.append(self.college_name)
        if self.course_name:
            parts.append(self.course_name)
        if self.section:
            parts.append(self.section.title())
        return " › ".join(parts) if parts else self.chunk_id


def _fmt_currency(val) -> str:
    try:
        return f"₹{int(val):,}"
    except Exception:
        return str(val)


def _chunk_course(college: dict[str, Any], course: dict[str, Any], idx: int) -> list[KBChunk]:
    """Produce several granular chunks for one course."""
    chunks: list[KBChunk] = []
    cid = college.get("id", f"col_{idx}")
    cname = college.get("name", "")
    course_name = course.get("name", "")
    prefix = f"{cname} – {course_name}"

    # ── Overview / fees chunk ─────────────────────────────────────
    fee = course.get("annual_fees_inr")
    hostel = course.get("hostel_fees_inr")
    seats = course.get("total_seats", "N/A")
    specs = ", ".join(course.get("specializations", []))
    overview_parts = [
        f"{prefix}.",
        f"Duration: {course.get('duration', 'N/A')}.",
        f"Total seats: {seats}.",
        f"Annual tuition fee: {_fmt_currency(fee) if fee else 'N/A'}.",
    ]
    if hostel:
        overview_parts.append(f"Annual hostel fee: {_fmt_currency(hostel)}.")
    if specs:
        overview_parts.append(f"Specializations available: {specs}.")
    if course.get("highlights"):
        overview_parts.append("Highlights: " + "; ".join(course["highlights"]) + ".")
    chunks.append(KBChunk(
        chunk_id=f"{cid}_{course_name}_overview",
        text=" ".join(overview_parts),
        college_id=cid,
        college_name=cname,
        course_name=course_name,
        section="overview",
        metadata={"annual_fees_inr": fee, "total_seats": seats},
    ))

    # ── Eligibility chunk ─────────────────────────────────────────
    elig = course.get("eligibility")
    if elig:
        parts = [f"Eligibility for {prefix}."]
        if elig.get("exam"):
            parts.append(f"Entrance exam required: {elig['exam']}.")
        if elig.get("min_marks_12th"):
            parts.append(f"Minimum Class 12 marks: {elig['min_marks_12th']}.")
        if elig.get("subjects"):
            parts.append(f"Required subjects in Class 12: {elig['subjects']}.")
        if elig.get("jee_advanced_rank"):
            parts.append(f"Approximate JEE Advanced rank needed: {elig['jee_advanced_rank']}.")
        if elig.get("jee_main_percentile"):
            parts.append(f"Approximate JEE Main percentile needed: {elig['jee_main_percentile']}.")
        if elig.get("bitsat_score"):
            parts.append(f"Approximate BITSAT score needed: {elig['bitsat_score']}.")
        if elig.get("viteee_score") or elig.get("met_score"):
            parts.append(f"Entrance score note: {elig.get('viteee_score') or elig.get('met_score')}.")
        if elig.get("gate_score") or elig.get("min_gate_score"):
            parts.append(f"GATE score info: {elig.get('gate_score') or elig.get('min_gate_score')}.")
        if elig.get("cuet_subjects"):
            parts.append(f"Recommended CUET subjects: {elig['cuet_subjects']}.")
        if elig.get("qualification"):
            parts.append(f"Qualification required: {elig['qualification']}.")
        if elig.get("home_state_quota"):
            parts.append(f"Seat quota note: {elig['home_state_quota']}.")
        if elig.get("age_limit"):
            parts.append(f"Age limit: {elig['age_limit']}.")
        chunks.append(KBChunk(
            chunk_id=f"{cid}_{course_name}_eligibility",
            text=" ".join(parts),
            college_id=cid,
            college_name=cname,
            course_name=course_name,
            section="eligibility",
            metadata={"exam": elig.get("exam")},
        ))

    # ── Application procedure chunk ───────────────────────────────
    app = course.get("application")
    if app:
        parts = [f"How to apply for {prefix}."]
        if app.get("portal"):
            parts.append(f"Application portal: {app['portal']}.")
        if app.get("procedure"):
            parts.append(f"Procedure: {app['procedure']}.")
        if app.get("documents"):
            parts.append("Documents required: " + ", ".join(app["documents"]) + ".")
        if app.get("application_fee"):
            parts.append(f"Application fee: {app['application_fee']}.")
        chunks.append(KBChunk(
            chunk_id=f"{cid}_{course_name}_application",
            text=" ".join(parts),
            college_id=cid,
            college_name=cname,
            course_name=course_name,
            section="application",
            metadata={},
        ))

    # ── Deadlines chunk ───────────────────────────────────────────
    deadlines = course.get("deadlines")
    if deadlines:
        parts = [f"Important dates and deadlines for {prefix} (SAMPLE dates – verify from official sources)."]
        for key, val in deadlines.items():
            label = key.replace("_", " ").title()
            parts.append(f"{label}: {val}.")
        chunks.append(KBChunk(
            chunk_id=f"{cid}_{course_name}_deadlines",
            text=" ".join(parts),
            college_id=cid,
            college_name=cname,
            course_name=course_name,
            section="deadlines",
            metadata=deadlines,
        ))

    return chunks


def _chunk_college_overview(college: dict[str, Any], idx: int) -> KBChunk:
    cid = college.get("id", f"col_{idx}")
    cname = college.get("name", "")
    parts = [
        f"{college.get('full_name', cname)}.",
        f"Location: {college.get('location', 'N/A')}.",
        f"Type: {college.get('type', 'N/A')}.",
    ]
    if college.get("nirf_rank"):
        parts.append(f"NIRF Rank: {college['nirf_rank']} (SAMPLE).")
    if college.get("naac_grade"):
        parts.append(f"NAAC Grade: {college['naac_grade']}.")
    if college.get("established"):
        parts.append(f"Established: {college['established']}.")
    if college.get("website"):
        parts.append(f"Official website: {college['website']}.")
    if college.get("overview"):
        parts.append(college["overview"])
    return KBChunk(
        chunk_id=f"{cid}_overview",
        text=" ".join(parts),
        college_id=cid,
        college_name=cname,
        section="college_overview",
        metadata={"location": college.get("location"), "type": college.get("type")},
    )


def _chunk_exam(exam: dict[str, Any]) -> KBChunk:
    name = exam.get("name", "")
    parts = [
        f"{exam.get('full_name', name)} ({name}).",
        f"Conducted by: {exam.get('conducted_by', 'N/A')}.",
    ]
    if exam.get("applicable_for"):
        parts.append("Applicable for admission to: " + ", ".join(exam["applicable_for"]) + ".")
    if exam.get("frequency"):
        parts.append(f"Frequency: {exam['frequency']}.")
    if exam.get("prerequisite"):
        parts.append(f"Prerequisite: {exam['prerequisite']}.")
    if exam.get("mode"):
        parts.append(f"Mode: {exam['mode']}.")
    if exam.get("subjects"):
        parts.append(f"Subjects: {exam['subjects']}.")
    if exam.get("total_marks"):
        parts.append(f"Total marks: {exam['total_marks']}.")
    if exam.get("website"):
        parts.append(f"Website: {exam['website']}.")
    return KBChunk(
        chunk_id=f"exam_{name}",
        text=" ".join(parts),
        college_id="",
        college_name="",
        course_name="",
        section="entrance_exam",
        metadata={"exam_name": name},
    )


def _chunk_general(info: dict[str, Any]) -> list[KBChunk]:
    chunks: list[KBChunk] = []

    # Reservation policy
    res = info.get("reservation_policy_india", {})
    if res.get("description"):
        chunks.append(KBChunk(
            chunk_id="general_reservation",
            text=f"Reservation policy in Indian government engineering colleges (SAMPLE): {res['description']}",
            section="general",
            metadata={},
        ))

    # Scholarships
    for sch in info.get("scholarship_info", []):
        parts = [f"Scholarship: {sch.get('name', '')}."]
        if sch.get("description"):
            parts.append(sch["description"] + ".")
        if sch.get("website"):
            parts.append(f"Website: {sch['website']}.")
        chunks.append(KBChunk(
            chunk_id=f"scholarship_{sch.get('name','')}",
            text=" ".join(parts),
            section="scholarship",
            metadata={},
        ))

    # Useful portals
    portals_text = "Useful admission portals: " + "; ".join(
        f"{p['name']} ({p['url']}) – {p.get('purpose','')}"
        for p in info.get("useful_portals", [])
    ) + "."
    chunks.append(KBChunk(
        chunk_id="general_portals",
        text=portals_text,
        section="general",
        metadata={},
    ))

    return chunks


class KnowledgeBase:
    """Loads the KB JSON and exposes a flat list of KBChunks."""

    def __init__(self, kb_path: str = KB_PATH):
        self.chunks: list[KBChunk] = []
        self.disclaimer: str = ""
        self._load(kb_path)

    def _load(self, path: str) -> None:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.disclaimer = data.get("_meta", {}).get("disclaimer", "")

        for idx, college in enumerate(data.get("colleges", [])):
            self.chunks.append(_chunk_college_overview(college, idx))
            for course in college.get("courses", []):
                self.chunks.extend(_chunk_course(college, course, idx))

        for exam in data.get("entrance_exams", []):
            self.chunks.append(_chunk_exam(exam))

        self.chunks.extend(_chunk_general(data.get("general_info", {})))

    def all_chunks(self) -> list[KBChunk]:
        return self.chunks


# Singleton for reuse across the app
_kb_instance: KnowledgeBase | None = None


def get_kb() -> KnowledgeBase:
    global _kb_instance
    if _kb_instance is None:
        _kb_instance = KnowledgeBase()
    return _kb_instance
