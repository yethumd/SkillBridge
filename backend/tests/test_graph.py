"""Skill knowledge graph, built in code from the match results."""

from app.schemas.common import CandidateProfile, CandidateSkill, JobProfile, JobRequirement
from app.services import graph as graph_service
from app.services import ranking
from app.services.matching import match


def req(name, required=True, category="Other", importance="high"):
    return JobRequirement(name=name, required=required, category=category, importance=importance)


def cand(*skills, years=3):
    return CandidateProfile(skills=[CandidateSkill(name=s, evidence=s, verified=True) for s in skills], total_years_experience=years)


JOB = JobProfile(
    role_title="Frontend Engineer",
    requirements=[req("React", category="Frontend"), req("TypeScript", category="Frontend"), req("Kubernetes", category="DevOps"), req("Jest", required=False, category="Testing")],
)


def build(profiles: dict[str, CandidateProfile], job=JOB):
    evals = [ranking.evaluate_candidate(cid, cid.title(), p, job, match(p, job)) for cid, p in profiles.items()]
    return graph_service.build_graph(job, ranking.rank_candidates(evals), profiles)


PROFILES = {
    "asha": cand("React.js", "TypeScript", "GraphQL", "Jest"),
    "ravi": cand("React", "TypeScript", "Vue.js"),
    "mia": cand("ReactJS", "Python"),
}


def node(g, node_id):
    return next(n for n in g.nodes if n.id == node_id)


def test_node_ids_are_unique():
    g = build(PROFILES)
    ids = [n.id for n in g.nodes]
    assert len(ids) == len(set(ids))


def test_edges_reference_existing_nodes_and_are_unique():
    g = build(PROFILES)
    ids = {n.id for n in g.nodes}
    assert all(e.source in ids and e.target in ids for e in g.edges)
    keys = [(e.source, e.target, e.relation) for e in g.edges]
    assert len(keys) == len(set(keys))


def test_spellings_merge_into_one_skill_node():
    g = build(PROFILES)
    react = [n for n in g.nodes if n.type == "skill" and n.label.lower().startswith("react")]
    assert len(react) == 1 and react[0].is_requirement and react[0].covered_by == 3


def test_extra_skill_spellings_merge_too():
    job = JobProfile(role_title="Dev", requirements=[req("Python")])
    g = build({"a": cand("Python", "React.js"), "b": cand("Python", "React")}, job)
    react = [n for n in g.nodes if n.type == "skill" and not n.is_requirement]
    assert len(react) == 1 and react[0].covered_by == 2


def test_uncovered_requirement_is_flagged():
    g = build(PROFILES)
    k8s = node(g, "skill:kubernetes")
    assert k8s.uncovered and k8s.covered_by == 0 and k8s.required
    assert not node(g, "skill:typescript").uncovered
    assert g.insights.uncovered_requirements == ["Kubernetes"]


def test_job_candidate_and_domain_nodes_and_relations():
    g = build(PROFILES)
    assert node(g, "job").label == "Frontend Engineer"
    asha = node(g, "cand:asha")
    assert asha.type == "candidate" and asha.rank == 1 and asha.score is not None
    assert node(g, "domain:Frontend").type == "domain"
    rels = {(e.source, e.target, e.relation) for e in g.edges}
    assert ("job", "skill:react", "requires") in rels
    assert ("cand:asha", "skill:react", "has") in rels
    assert ("skill:react", "domain:Frontend", "in_domain") in rels
    assert not any(n.id == "domain:Other" for n in g.nodes)


def test_partial_match_gets_partial_edge():
    job = JobProfile(role_title="Dev", requirements=[JobRequirement(name="Kubernetes", related_skills=["Docker"])])
    g = build({"a": cand("Docker"), "b": cand("Python")}, job)
    assert any(e.source == "cand:a" and e.target == "skill:kubernetes" and e.relation == "partial" for e in g.edges)
    assert not node(g, "skill:kubernetes").uncovered


def test_insights_most_common_and_unique_strengths():
    g = build(PROFILES)
    assert g.insights.most_common_skills[0] == ("React", 3)
    assert ("TypeScript", 2) in g.insights.most_common_skills
    assert "GraphQL" in g.insights.unique_strengths["Asha"]
    assert "Jest" in g.insights.unique_strengths["Asha"]
    assert "Python" in g.insights.unique_strengths["Mia"]
    assert "React" not in g.insights.unique_strengths.get("Ravi", [])


def test_graph_stays_readable():
    many = [f"Skill{i}" for i in range(40)]
    profiles = {f"c{i}": cand("React", *many[i * 8 : i * 8 + 8]) for i in range(5)}
    g = build(profiles)
    assert len(g.nodes) <= graph_service.MAX_NODES
    ids = {n.id for n in g.nodes}
    assert all(e.source in ids and e.target in ids for e in g.edges)
    assert all(node(g, f"cand:c{i}") for i in range(5))
    assert all(f"skill:{r}" in ids for r in ("react", "typescript", "kubernetes", "jest"))


def test_empty_job_still_builds():
    g = build({"a": cand("Python"), "b": cand("Go")}, JobProfile())
    assert node(g, "job").label == "Job" and g.insights.uncovered_requirements == []
