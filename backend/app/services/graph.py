"""Skill knowledge graph for the recruiter dashboard, built in code from the match results.

Nodes: the job, each candidate, skills (every requirement, each candidate's matched skills
and a few extra skills) and domains. Skills are merged with normalize(), so "React.js"
and "React" are one node. Edges: job -requires-> skill, candidate -has/partial-> skill,
skill -in_domain-> domain.
"""

from __future__ import annotations

from collections import Counter

from app.fallback.skills import category_of
from app.schemas.common import CandidateProfile, JobProfile
from app.schemas.recruiter import CandidateEvaluation, GraphEdge, GraphInsights, GraphNode, SkillGraph
from app.services.matching import normalize

MAX_NODES = 60  # keeps the graph readable on screen
MAX_EXTRA_SKILLS_PER_CANDIDATE = 6
TOP_COMMON_SKILLS = 3
MAX_UNIQUE_STRENGTHS = 5
SKIPPED_DOMAINS = {"", "Other"}  # a catch-all domain node adds clutter, not insight


def _skill_id(name: str) -> str:
    return f"skill:{normalize(name) or name.strip().lower()}"


def build_graph(
    job: JobProfile, ranked: list[CandidateEvaluation], profiles: dict[str, CandidateProfile]
) -> SkillGraph:
    nodes: dict[str, GraphNode] = {}
    edges: dict[tuple[str, str, str], GraphEdge] = {}
    domain_of: dict[str, str] = {}  # skill node id -> domain name
    holders: dict[str, set[str]] = {}  # skill node id -> candidate ids that fully have it
    partial_holders: dict[str, set[str]] = {}

    def add_edge(source: str, target: str, relation: str) -> None:
        edges.setdefault((source, target, relation), GraphEdge(source=source, target=target, relation=relation))

    # Job and its requirements
    nodes["job"] = GraphNode(id="job", label=job.role_title or "Job", type="job")
    for r in job.requirements:
        sid = _skill_id(r.name)
        if sid in nodes:
            continue
        nodes[sid] = GraphNode(id=sid, label=r.name, type="skill", is_requirement=True, required=r.required, importance=r.importance)
        domain_of[sid] = r.category if r.category not in SKIPPED_DOMAINS else category_of(r.name)
        add_edge("job", sid, "requires")

    # Candidates and the requirements they cover
    for e in ranked:
        cid = f"cand:{e.id}"
        nodes[cid] = GraphNode(id=cid, label=e.name, type="candidate", score=e.overall_score, rank=e.rank)
        for m in e.match.have:
            sid = _skill_id(m.requirement)
            holders.setdefault(sid, set()).add(e.id)
            add_edge(cid, sid, "has")
        for p in e.match.partial:
            sid = _skill_id(p.requirement)
            partial_holders.setdefault(sid, set()).add(e.id)
            add_edge(cid, sid, "partial")

    # Extra skills (not asked for by the job): count holders across candidates first
    extra_holders: dict[str, set[str]] = {}
    extra_label: dict[str, str] = {}
    extra_domain: dict[str, str] = {}
    for e in ranked:
        profile = profiles.get(e.id)
        categories = {normalize(s.name): s.category for s in (profile.skills if profile else [])}
        for name in e.match.extra_skills[:MAX_EXTRA_SKILLS_PER_CANDIDATE]:
            sid = _skill_id(name)
            if sid in nodes:  # already a requirement node
                continue
            extra_holders.setdefault(sid, set()).add(e.id)
            extra_label.setdefault(sid, name)
            category = categories.get(normalize(name), "Other")
            extra_domain.setdefault(sid, category if category not in SKIPPED_DOMAINS else category_of(name))

    # Add the most shared extra skills while the node budget allows (domains included)
    def domains_needed(extra_ids: list[str]) -> int:
        names = {d for d in domain_of.values() if d not in SKIPPED_DOMAINS}
        names |= {extra_domain[s] for s in extra_ids if extra_domain[s] not in SKIPPED_DOMAINS}
        return len(names)

    kept: list[str] = []
    for sid in sorted(extra_holders, key=lambda s: -len(extra_holders[s])):
        if len(nodes) + len(kept) + 1 + domains_needed([*kept, sid]) > MAX_NODES:
            continue
        kept.append(sid)
    for sid in kept:
        nodes[sid] = GraphNode(id=sid, label=extra_label[sid], type="skill")
        domain_of[sid] = extra_domain[sid]
        holders[sid] = extra_holders[sid]
        for cand_id in extra_holders[sid]:
            add_edge(f"cand:{cand_id}", sid, "has")

    # Coverage on skill nodes
    for sid, n in nodes.items():
        if n.type != "skill":
            continue
        n.covered_by = len(holders.get(sid, set()))
        n.uncovered = n.is_requirement and n.covered_by == 0 and not partial_holders.get(sid)

    # Domains
    for sid, domain in list(domain_of.items()):
        if domain in SKIPPED_DOMAINS or sid not in nodes:
            continue
        did = f"domain:{domain}"
        nodes.setdefault(did, GraphNode(id=did, label=domain, type="domain"))
        add_edge(sid, did, "in_domain")

    return SkillGraph(nodes=list(nodes.values()), edges=list(edges.values()), insights=_insights(nodes, holders, ranked))


def _insights(nodes: dict[str, GraphNode], holders: dict[str, set[str]], ranked: list[CandidateEvaluation]) -> GraphInsights:
    skills = [n for n in nodes.values() if n.type == "skill"]
    uncovered = [n.label for n in sorted((n for n in skills if n.uncovered), key=lambda n: not n.required)]

    counts = Counter({n.label: n.covered_by for n in skills if n.covered_by > 0})
    most_common = [(label, count) for label, count in counts.most_common(TOP_COMMON_SKILLS)]

    names = {e.id: e.name for e in ranked}
    unique: dict[str, list[str]] = {}
    for sid, who in holders.items():
        if len(who) == 1 and sid in nodes and len(ranked) > 1:
            (only,) = who
            unique.setdefault(names[only], []).append(nodes[sid].label)
    unique = {name: skills_[:MAX_UNIQUE_STRENGTHS] for name, skills_ in unique.items()}

    return GraphInsights(uncovered_requirements=uncovered, most_common_skills=most_common, unique_strengths=unique)
