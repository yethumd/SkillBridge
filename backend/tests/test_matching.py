from app.schemas.common import CandidateProfile, CandidateSkill, JobProfile, JobRequirement
from app.services.matching import match, normalize


def test_normalize_aliases():
    assert normalize("React.js") == normalize("ReactJS") == normalize("react")
    assert normalize("JS") == normalize("JavaScript")
    assert normalize("Node.js") == normalize("NodeJS") == normalize("node")
    assert normalize("K8s") == normalize("Kubernetes")
    assert normalize("C++") == "c++"
    assert normalize("C#") == "c#"
    assert normalize("Mentorship") == normalize("Mentoring")


def _candidate(*skills: tuple[str, float | None]) -> CandidateProfile:
    return CandidateProfile(skills=[CandidateSkill(name=n, years=y, evidence=n, verified=True) for n, y in skills])


def test_have_partial_missing_and_score():
    candidate = _candidate(("ReactJS", 3), ("Vue.js", 2), ("Python", 1), ("Figma", None))
    job = JobProfile(
        requirements=[
            JobRequirement(name="React", importance="high", required=True),
            JobRequirement(name="Angular", importance="medium", required=True, related_skills=["Vue.js"]),
            JobRequirement(name="Python", importance="medium", required=True, min_years=3),
            JobRequirement(name="Kubernetes", importance="low", required=False),
        ]
    )

    result = match(candidate, job)

    assert [h.requirement for h in result.have] == ["React"]
    assert {p.requirement for p in result.partial} == {"Angular", "Python"}
    assert [m.requirement for m in result.missing] == ["Kubernetes"]
    assert result.extra_skills == ["Figma"]
    # weights: React 3 (full) + Angular 2 (half) + Python 2 (half) + Kubernetes 0.5 (none) = 5 / 7.5
    assert result.match_score == 67
    assert result.required_coverage == 67
    assert result.nice_coverage == 0


def test_empty_job_scores_zero():
    assert match(_candidate(("React", 1)), JobProfile()).match_score == 0


def test_any_alternative_fully_satisfies_requirement():
    job = JobProfile(
        requirements=[JobRequirement(name="FastAPI", importance="medium", required=True, alternatives=["Django"])]
    )
    result = match(_candidate(("Django", 3)), job)
    assert [(h.requirement, h.skill) for h in result.have] == [("FastAPI", "Django")]
    assert result.match_score == 100
    assert result.extra_skills == []
