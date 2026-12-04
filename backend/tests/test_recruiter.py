"""POST /api/recruiter/evaluate, with the LLM forced down so it uses the fallbacks."""

import pytest
from fastapi.testclient import TestClient

from app.llm.gateway import LLMError
from app.main import app
from app.services import extraction, ranking

client = TestClient(app)

JD = "Backend Engineer. Required: Python, FastAPI, PostgreSQL, Docker. Nice to have: Kubernetes. 3+ years of experience."
CV_STRONG = "Asha Perera. Backend engineer, 5 years. Python, FastAPI, PostgreSQL, Docker and Kubernetes in production."
CV_WEAK = "Ravi Kumar. Frontend developer, 2 years. React, TypeScript, CSS and some Python scripting."


@pytest.fixture(autouse=True)
def llm_down(monkeypatch):
    async def down(*args, **kwargs):
        raise LLMError("LLM is down (test)")

    monkeypatch.setattr(extraction, "call_llm", down)
    monkeypatch.setattr(ranking, "call_llm", down)


def body(*cvs, blind=False):
    return {
        "jd_text": JD,
        "candidates": [{"id": f"c{i}", "name": name, "cv_text": cv} for i, (name, cv) in enumerate(cvs)],
        "blind_mode": blind,
    }


def test_fewer_than_two_candidates_is_422():
    assert client.post("/api/recruiter/evaluate", json=body(("Asha", CV_STRONG))).status_code == 422


def test_empty_cv_is_422_naming_the_candidate():
    r = client.post("/api/recruiter/evaluate", json=body(("Asha", CV_STRONG), ("Ravi", "hi")))
    assert r.status_code == 422
    assert r.json()["detail"] == "CV for 'Ravi' is empty or too short."


def test_duplicate_ids_are_422():
    b = body(("Asha", CV_STRONG), ("Ravi", CV_WEAK))
    b["candidates"][1]["id"] = "c0"
    assert client.post("/api/recruiter/evaluate", json=b).status_code == 422


def test_evaluate_degrades_without_llm_and_ranks_in_code():
    r = client.post("/api/recruiter/evaluate", json=body(("Ravi", CV_WEAK), ("Asha", CV_STRONG)))
    assert r.status_code == 200
    data, meta = r.json()["data"], r.json()["meta"]
    assert meta["status"] == "degraded" and meta["warnings"]
    assert len(meta["warnings"]) == len(set(meta["warnings"]))
    assert [c["name"] for c in data["candidates"]] == ["Asha", "Ravi"]
    assert [c["rank"] for c in data["candidates"]] == [1, 2]
    assert data["recommendation"]["candidate_name"] == "Asha"
    assert data["recommendation"]["source"] == "fallback"
    ids = {n["id"] for n in data["graph"]["nodes"]}
    assert {"job", "cand:c0", "cand:c1"} <= ids


def test_blind_mode_hides_names():
    r = client.post("/api/recruiter/evaluate", json=body(("Ravi", CV_WEAK), ("Asha", CV_STRONG), blind=True))
    assert r.status_code == 200
    names = {c["name"] for c in r.json()["data"]["candidates"]}
    assert names == {"Candidate 1", "Candidate 2"}
    assert r.json()["data"]["recommendation"]["candidate_name"] == "Candidate 2"
