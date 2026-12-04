import asyncio

import pytest

from app.llm.gateway import LLMResult
from app.schemas.common import CVExtraction, ExtractedSkill, JDExtraction, JobRequirement
from app.services import extraction

CV = "Jane Doe. Built apps with React, TypeScript and Python. Mentored two juniors."
JD = "Backend Engineer. Requirements: FastAPI or Django, PostgreSQL, Docker. Nice to have: Redis."


@pytest.fixture(autouse=True)
def _clear_cache():
    extraction._cache.clear()
    yield
    extraction._cache.clear()


def _fake_llm(monkeypatch, data):
    async def fake(messages, schema, **kw):
        return LLMResult(data=data, attempts=1, seconds=0.1)

    monkeypatch.setattr(extraction, "call_llm", fake)


def _req(name, **kw):
    defaults = dict(category="Backend", importance="medium", required=True, min_years=None, alternatives=[], related_skills=[])
    return JobRequirement(name=name, **{**defaults, **kw})


def test_alternatives_are_not_listed_again(monkeypatch):
    _fake_llm(
        monkeypatch,
        JDExtraction(requirements=[_req("FastAPI", alternatives=["Django"]), _req("Django"), _req("PostgreSQL")]),
    )
    job, _ = asyncio.run(extraction.extract_job(JD))
    assert [r.name for r in job.requirements] == ["FastAPI", "PostgreSQL"]
    assert job.requirements[0].alternatives == ["Django"]


def test_unreliable_not_a_jd_flag_is_ignored_when_requirements_found(monkeypatch):
    _fake_llm(
        monkeypatch,
        JDExtraction(is_job_description=False, requirements=[_req("FastAPI"), _req("PostgreSQL"), _req("Docker")]),
    )
    _, meta = asyncio.run(extraction.extract_job(JD))
    assert not any("job description" in w for w in meta.warnings)


def test_not_a_jd_warning_when_little_found(monkeypatch):
    _fake_llm(monkeypatch, JDExtraction(is_job_description=False, requirements=[]))
    _, meta = asyncio.run(extraction.extract_job("This is a recipe for banana bread with flour and sugar."))
    assert any("doesn't look like a job description" in w for w in meta.warnings)


def test_not_a_cv_warning_only_when_few_skills(monkeypatch):
    skills = [ExtractedSkill(name=n, evidence=n) for n in ("React", "TypeScript", "Python")]
    _fake_llm(monkeypatch, CVExtraction(is_cv=False, skills=skills))
    _, meta = asyncio.run(extraction.extract_candidate(CV))
    assert not any("doesn't look like a CV" in w for w in meta.warnings)


SAMPLE_CV = """Jane Doe
jane.doe@example.com
Experience
Software Engineer - Acme (2021 - Present)
- Built React apps with TypeScript
Education
BSc Computer Science (2016 - 2020)
"""

SAMPLE_JD = """Frontend Engineer
About the role
We are looking for a Frontend Engineer.
Requirements
- React, TypeScript
Nice to have
- GraphQL
What we offer
Hybrid work and a learning budget.
"""


def test_looks_like_detects_each_document_type():
    assert extraction.looks_like(SAMPLE_CV) == "cv"
    assert extraction.looks_like(SAMPLE_JD) == "jd"
    assert extraction.looks_like("Chocolate cake: mix flour, eggs and sugar, then bake.") is None


def test_swapped_documents_are_flagged(monkeypatch):
    skills = [ExtractedSkill(name=n, evidence=n) for n in ("React", "TypeScript", "GraphQL")]
    _fake_llm(monkeypatch, CVExtraction(is_cv=False, skills=skills))
    _, cv_meta = asyncio.run(extraction.extract_candidate(SAMPLE_JD))
    assert any("swap" in w for w in cv_meta.warnings)

    _fake_llm(monkeypatch, JDExtraction(is_job_description=False, requirements=[_req("React"), _req("TypeScript"), _req("Git")]))
    _, jd_meta = asyncio.run(extraction.extract_job(SAMPLE_CV))
    assert any("swap" in w for w in jd_meta.warnings)


def test_correct_documents_get_no_swap_warning(monkeypatch):
    skills = [ExtractedSkill(name=n, evidence=n) for n in ("React", "TypeScript")]
    _fake_llm(monkeypatch, CVExtraction(skills=skills))
    _, meta = asyncio.run(extraction.extract_candidate(SAMPLE_CV))
    assert meta.warnings == []


def test_cached_result_keeps_its_warnings(monkeypatch):
    _fake_llm(monkeypatch, CVExtraction(is_cv=False, skills=[]))
    recipe = "Chocolate cake: mix 200g flour, 2 eggs and 100g sugar, then bake for 35 minutes."
    _, first = asyncio.run(extraction.extract_candidate(recipe))
    _, second = asyncio.run(extraction.extract_candidate(recipe))
    assert any("doesn't look like a CV" in w for w in first.warnings)
    assert second.warnings == first.warnings
