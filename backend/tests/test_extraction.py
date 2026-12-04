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
