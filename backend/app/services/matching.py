"""Skill matching and scoring, calculated in code so results are explainable and repeatable.

Used by both sides: gap analysis (applicant) and candidate ranking (recruiter).
"""

from __future__ import annotations

import re

from app.schemas.common import (
    CandidateProfile,
    CandidateSkill,
    Importance,
    JobProfile,
    JobRequirement,
    MatchResult,
    MissingSkill,
    PartialMatch,
    SkillMatch,
)

IMPORTANCE_WEIGHT: dict[str, float] = {"high": 3.0, "medium": 2.0, "low": 1.0}
NICE_TO_HAVE_FACTOR = 0.5  # a nice-to-have counts half as much as a must-have
PARTIAL_CREDIT = 0.5

# Canonical names for common spellings. The fallback skill dictionary can extend this
# by exposing SYNONYMS = {"alias": "canonical"} in app/fallback/skills.py.
_ALIASES: dict[str, str] = {
    "js": "javascript",
    "ecmascript": "javascript",
    "ts": "typescript",
    "node": "nodejs",
    "reactjs": "react",
    "react js": "react",
    "vue": "vuejs",
    "nextjs": "next",
    "postgres": "postgresql",
    "psql": "postgresql",
    "mongo": "mongodb",
    "k8s": "kubernetes",
    "amazon web services": "aws",
    "google cloud platform": "gcp",
    "google cloud": "gcp",
    "microsoft azure": "azure",
    "golang": "go",
    "ml": "machine learning",
    "dl": "deep learning",
    "ci cd": "cicd",
    "ci/cd": "cicd",
    "continuous integration": "cicd",
    "rest": "rest api",
    "restful api": "rest api",
    "restful apis": "rest api",
    "rest apis": "rest api",
    "team lead": "team leadership",
    "leadership": "team leadership",
    "mentorship": "mentoring",
    "mentoring junior developers": "mentoring",
    "coaching": "mentoring",
}

try:  # optional extension owned by the fallback module
    from app.fallback.skills import SYNONYMS as _EXTRA_SYNONYMS  # type: ignore[attr-defined]
except (ImportError, AttributeError):
    _EXTRA_SYNONYMS = {}


def normalize(name: str) -> str:
    """Canonical lowercase key for a skill name: 'React.js' -> 'react', 'JS' -> 'javascript'."""
    key = name.lower().strip()
    key = re.sub(r"\(.*?\)", "", key)  # drop "(ES6)" style notes
    key = key.replace("&", " and ")
    key = re.sub(r"[^a-z0-9+#/. ]", " ", key)
    key = re.sub(r"\s+", " ", key).strip()
    for table in (_EXTRA_SYNONYMS, _ALIASES):
        if key in table:
            key = table[key].lower()
    key = re.sub(r"\.?js$", "", key).strip() or key  # react.js -> react, node.js -> node
    key = key.replace(".", "").strip()
    return _ALIASES.get(key, key)


def _find_skill(req_key: str, skills: dict[str, CandidateSkill]) -> CandidateSkill | None:
    if req_key in skills:
        return skills[req_key]
    # Multi-word containment: "aws" matches "aws lambda", "docker" matches "docker compose".
    for key, skill in skills.items():
        if len(req_key) >= 3 and len(key) >= 3 and (
            re.search(rf"\b{re.escape(req_key)}\b", key) or re.search(rf"\b{re.escape(key)}\b", req_key)
        ):
            return skill
    return None


def _weight(importance: Importance, required: bool) -> float:
    return IMPORTANCE_WEIGHT[importance] * (1.0 if required else NICE_TO_HAVE_FACTOR)


def _pct(part: float, total: float) -> int:
    return round(100 * part / total) if total else 0


def match(candidate: CandidateProfile, job: JobProfile) -> MatchResult:
    skills = {normalize(s.name): s for s in candidate.skills}
    used: set[str] = set()

    have: list[SkillMatch] = []
    partial: list[PartialMatch] = []
    missing: list[MissingSkill] = []

    earned = total = 0.0
    req_earned = req_total = nice_earned = nice_total = 0.0

    for req in job.requirements:
        weight = _weight(req.importance, req.required)
        credit = _evaluate(req, skills, used, have, partial, missing)

        earned += weight * credit
        total += weight
        if req.required:
            req_earned, req_total = req_earned + credit, req_total + 1
        else:
            nice_earned, nice_total = nice_earned + credit, nice_total + 1

    extra = [s.name for key, s in skills.items() if key not in used]

    return MatchResult(
        match_score=_pct(earned, total),
        required_coverage=_pct(req_earned, req_total),
        nice_coverage=_pct(nice_earned, nice_total),
        have=have,
        partial=partial,
        missing=missing,
        extra_skills=extra,
    )


def _evaluate(
    req: JobRequirement,
    skills: dict[str, CandidateSkill],
    used: set[str],
    have: list[SkillMatch],
    partial: list[PartialMatch],
    missing: list[MissingSkill],
) -> float:
    """Classify one requirement as have / partial / missing and return its credit (1, 0.5, 0)."""
    skill = None
    for option in (req.name, *req.alternatives):  # "FastAPI or Django": either one fully satisfies it
        skill = _find_skill(normalize(option), skills)
        if skill is not None:
            break

    if skill is not None:
        used.add(normalize(skill.name))
        if req.min_years and skill.years is not None and skill.years < req.min_years:
            partial.append(
                PartialMatch(
                    requirement=req.name,
                    via_skill=skill.name,
                    note=f"Has {skill.years:g} year(s), role asks for {req.min_years:g}+",
                    importance=req.importance,
                    required=req.required,
                )
            )
            return PARTIAL_CREDIT
        have.append(
            SkillMatch(
                requirement=req.name,
                skill=skill.name,
                evidence=skill.evidence,
                verified=skill.verified,
                importance=req.importance,
                required=req.required,
            )
        )
        return 1.0

    for related in req.related_skills:
        rel = _find_skill(normalize(related), skills)
        if rel is not None:
            used.add(normalize(rel.name))
            partial.append(
                PartialMatch(
                    requirement=req.name,
                    via_skill=rel.name,
                    note=f"{rel.name} experience transfers to {req.name}",
                    importance=req.importance,
                    required=req.required,
                )
            )
            return PARTIAL_CREDIT

    missing.append(
        MissingSkill(requirement=req.name, category=req.category, importance=req.importance, required=req.required)
    )
    return 0.0
