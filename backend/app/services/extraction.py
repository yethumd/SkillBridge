"""CV and job description extraction: text -> structured profile.

Flow: LLM extraction (schema-constrained) -> evidence check against the source text
-> profile. If the LLM fails, a keyword-based fallback keeps the app working and the
result is marked as degraded.
"""

from __future__ import annotations

import hashlib
from datetime import date
import logging
import re

from app.core.config import get_settings
from app.llm.gateway import LLMError, call_llm
from app.llm.prompt_loader import load_prompt
from app.schemas.common import (
    CandidateProfile,
    CandidateSkill,
    CVExtraction,
    JDExtraction,
    JobProfile,
    JobRequirement,
    ResponseMeta,
)
from app.services.matching import normalize

log = logging.getLogger("skillbridge.extraction")

MAX_INPUT_CHARS = 30_000
MIN_INPUT_CHARS = 30
MIN_ITEMS_FOR_VALID_DOC = 3  # a "not a CV/JD" flag is ignored when at least this many skills/requirements were found

try:  # rule-based extractor owned by the fallback module (app/fallback/skills.py)
    from app.fallback.skills import extract_skills_by_keyword as _fallback_keywords  # type: ignore[attr-defined]
except (ImportError, AttributeError):
    _fallback_keywords = None

# Minimal built-in list, used only if the fallback module isn't available.
_BASIC_SKILLS = [
    "Python", "Java", "JavaScript", "TypeScript", "C#", "C++", "Go", "PHP", "Ruby", "Kotlin", "Swift",
    "React", "Angular", "Vue.js", "Next.js", "Node.js", "Express", "Django", "Flask", "FastAPI", "Spring",
    ".NET", "HTML", "CSS", "Tailwind", "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis", "GraphQL",
    "REST API", "Docker", "Kubernetes", "AWS", "Azure", "GCP", "Terraform", "Linux", "Git", "CI/CD",
    "Jenkins", "GitHub Actions", "Jest", "Selenium", "Machine Learning", "Deep Learning", "TensorFlow",
    "PyTorch", "Pandas", "Figma", "Flutter", "React Native", "Agile", "Scrum", "Team Leadership",
]

# Cache successful LLM extractions by content hash: same document -> same, instant result.
# The warnings are cached too, so a repeat request shows the same warnings.
_cache: dict[str, tuple[CandidateProfile | JobProfile, list[str]]] = {}

# Section headings and phrases typical of each document type. They catch a CV and a job
# description pasted into each other's boxes, which the LLM flag alone can't (a swapped
# document is still full of skills).
_JD_MARKERS = [
    r"\babout the (role|job|position)\b",
    r"\bresponsibilities\b",
    r"\brequirements\b",
    r"\bqualifications\b",
    r"\bwe('re| are) looking for\b",
    r"\bwhat you('ll| will) do\b",
    r"\bnice[ -]to[ -]have\b",
    r"\b(what we offer|we offer|benefits)\b",
    r"\bthe ideal candidate\b",
    r"\b(how to apply|apply now)\b",
]
_CV_MARKERS = [
    r"^\s*(work |professional )?experience\s*:?\s*$",
    r"^\s*education\s*:?\s*$",
    r"^\s*(certifications?|projects|references|languages)\s*:?\s*$",
    r"\b(curriculum vitae|resume|résumé)\b",
    r"[\w.+-]+@[\w-]+\.[\w.]+",  # email address
    r"\b(19|20)\d{2}\s*[-–]\s*((19|20)\d{2}|present)\b",  # date range such as 2019 - 2022
]
MIN_MARKERS = 2


class InputError(ValueError):
    """The user's input can't be analyzed (empty, too short, ...)."""


def _prepare(text: str, label: str, meta: ResponseMeta) -> str:
    text = (text or "").strip()
    if len(text) < MIN_INPUT_CHARS:
        raise InputError(f"The {label} is empty or too short to analyze.")
    if len(text) > MAX_INPUT_CHARS:
        meta.warnings.append(f"The {label} is very long; only the first {MAX_INPUT_CHARS:,} characters were analyzed.")
        text = text[:MAX_INPUT_CHARS]
    return text


def _key(kind: str, text: str) -> str:
    return kind + ":" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _mentions(term: str, squashed_text: str) -> bool:
    """Whole-word, case-insensitive check (so 'Go' doesn't match 'good')."""
    term = _squash(term)
    return bool(term) and re.search(rf"(?<![\w]){re.escape(term)}(?![\w])", squashed_text) is not None


def _count_markers(patterns: list[str], text: str) -> int:
    return sum(1 for p in patterns if re.search(p, text, flags=re.IGNORECASE | re.MULTILINE))


def looks_like(text: str) -> str | None:
    """'cv', 'jd' or None (unclear), from the document's structure rather than the LLM."""
    jd, cv = _count_markers(_JD_MARKERS, text), _count_markers(_CV_MARKERS, text)
    if jd >= MIN_MARKERS and jd > cv:
        return "jd"
    if cv >= MIN_MARKERS and cv > jd:
        return "cv"
    return None


def _keyword_skills(text: str) -> list[str]:
    if _fallback_keywords is not None:
        try:
            return list(dict.fromkeys(_fallback_keywords(text)))
        except Exception:  # noqa: BLE001 - fallback must never break the request
            log.exception("fallback keyword extractor failed; using built-in list")
    found = []
    for skill in _BASIC_SKILLS:
        if re.search(rf"(?<![\w]){re.escape(skill)}(?![\w])", text, flags=re.IGNORECASE):
            found.append(skill)
    return found


# ---------------------------------------------------------------------------
# CV
# ---------------------------------------------------------------------------


def _verify_skills(extraction: CVExtraction, cv_text: str, meta: ResponseMeta) -> list[CandidateSkill]:
    """Keep only skills backed by the CV text: evidence quote or skill name must appear in it."""
    source = _squash(cv_text)
    skills: list[CandidateSkill] = []
    seen: set[str] = set()
    dropped: list[str] = []

    for s in extraction.skills:
        key = normalize(s.name)
        if not key or key in seen:
            continue
        evidence_found = bool(s.evidence) and _squash(s.evidence) in source
        name_found = _mentions(s.name, source) or _mentions(key, source)
        if not (evidence_found or name_found):
            dropped.append(s.name)
            continue
        seen.add(key)
        years = s.years if s.years is not None and 0 <= s.years <= 50 else None
        skills.append(CandidateSkill(**s.model_dump(exclude={"years"}), years=years, verified=evidence_found))

    if dropped:
        meta.warnings.append(f"Ignored {len(dropped)} skill(s) not supported by the CV text: {', '.join(dropped[:5])}.")
    return skills


def _fallback_candidate(cv_text: str) -> CandidateProfile:
    return CandidateProfile(
        skills=[CandidateSkill(name=n, evidence=n, verified=True) for n in _keyword_skills(cv_text)],
        source="fallback",
    )


async def extract_candidate(cv_text: str) -> tuple[CandidateProfile, ResponseMeta]:
    meta = ResponseMeta()
    text = _prepare(cv_text, "CV", meta)

    if looks_like(text) == "jd":
        meta.warnings.append("The CV looks like a job description. Did you swap the CV and the job description?")

    cache_key = _key("cv", text)
    if (cached := _cache.get(cache_key)) and isinstance(cached[0], CandidateProfile):
        meta.warnings.extend(cached[1])
        return cached[0], meta
    warnings_before = len(meta.warnings)

    try:
        result = await call_llm(
            [
                {"role": "system", "content": load_prompt("extract_cv")},
                {"role": "user", "content": f"Today's date: {date.today().isoformat()}\n<cv>\n{text}\n</cv>"},
            ],
            CVExtraction,
            task="extract_cv",
        )
    except LLMError as e:
        log.warning("CV extraction fell back to keywords: %s", e)
        meta.status = "degraded"
        meta.llm_calls += get_settings().llm_max_retries
        meta.warnings.append("AI analysis of the CV was unavailable; skills were detected by keyword matching.")
        return _fallback_candidate(text), meta

    meta.llm_calls += result.attempts
    data = result.data
    profile = CandidateProfile(
        name=data.candidate_name,
        headline=data.headline,
        total_years_experience=data.total_years_experience
        if data.total_years_experience is not None and 0 <= data.total_years_experience <= 60
        else None,
        skills=_verify_skills(data, text, meta),
    )
    # The model's yes/no flag alone is unreliable; only warn when little was extracted too.
    if not data.is_cv and len(profile.skills) < MIN_ITEMS_FOR_VALID_DOC and looks_like(text) != "jd":
        meta.warnings.append("This document doesn't look like a CV. Results may be unreliable.")
    _cache[cache_key] = (profile, meta.warnings[warnings_before:])
    return profile, meta


# ---------------------------------------------------------------------------
# Job description
# ---------------------------------------------------------------------------


def _fallback_job(jd_text: str) -> JobProfile:
    return JobProfile(
        requirements=[JobRequirement(name=n) for n in _keyword_skills(jd_text)],
        source="fallback",
    )


async def extract_job(jd_text: str) -> tuple[JobProfile, ResponseMeta]:
    meta = ResponseMeta()
    text = _prepare(jd_text, "job description", meta)

    if looks_like(text) == "cv":
        meta.warnings.append("The job description looks like a CV. Did you swap the CV and the job description?")

    cache_key = _key("jd", text)
    if (cached := _cache.get(cache_key)) and isinstance(cached[0], JobProfile):
        meta.warnings.extend(cached[1])
        return cached[0], meta
    warnings_before = len(meta.warnings)

    try:
        result = await call_llm(
            [
                {"role": "system", "content": load_prompt("extract_jd")},
                {"role": "user", "content": f"<jd>\n{text}\n</jd>"},
            ],
            JDExtraction,
            task="extract_jd",
        )
    except LLMError as e:
        log.warning("JD extraction fell back to keywords: %s", e)
        meta.status = "degraded"
        meta.llm_calls += get_settings().llm_max_retries
        meta.warnings.append("AI analysis of the job description was unavailable; requirements were detected by keyword matching.")
        return _fallback_job(text), meta

    meta.llm_calls += result.attempts
    data = result.data
    seen: set[str] = set()
    requirements = []
    for req in data.requirements:
        key = normalize(req.name)
        if key and key not in seen:
            seen.add(key)
            alternatives = [a for a in req.alternatives if normalize(a) and normalize(a) != key][:4]
            seen.update(normalize(a) for a in alternatives)  # don't list an alternative again on its own
            requirements.append(
                req.model_copy(update={"alternatives": alternatives, "related_skills": req.related_skills[:4]})
            )

    if not data.is_job_description and len(requirements) < MIN_ITEMS_FOR_VALID_DOC and looks_like(text) != "cv":
        meta.warnings.append("This text doesn't look like a job description. Results may be unreliable.")
    if not requirements:
        meta.warnings.append("No clear requirements were found in the job description.")

    profile = JobProfile(
        role_title=data.role_title,
        seniority=data.seniority,
        domain=data.domain,
        requirements=requirements,
    )
    _cache[cache_key] = (profile, meta.warnings[warnings_before:])
    return profile, meta
