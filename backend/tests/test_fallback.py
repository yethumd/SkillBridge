"""Fallback skill dictionary: the safety net when the LLM is down."""

import pytest

from app.fallback.skills import CATEGORIES, SKILLS, SYNONYMS, category_of, extract_skills_by_keyword
from app.services.matching import normalize


def test_aliases_map_to_canonical_names_in_order():
    assert extract_skills_by_keyword("Experienced in JS, ReactJS and k8s") == ["JavaScript", "React", "Kubernetes"]


def test_go_does_not_match_inside_words():
    assert "Go" not in extract_skills_by_keyword("good communication and a go-getter attitude")


def test_go_matches_as_a_language():
    assert "Go" in extract_skills_by_keyword("Backend services in Go and Python")


def test_java_does_not_match_inside_javascript():
    assert extract_skills_by_keyword("Frontend work in JavaScript") == ["JavaScript"]


def test_symbol_skills_are_found():
    found = extract_skills_by_keyword("Worked with C++, C# and .NET on Windows services")
    assert {"C++", "C#", ".NET"} <= set(found)


def test_no_duplicates_and_first_seen_order():
    assert extract_skills_by_keyword("Docker, AWS, docker compose, Amazon Web Services") == ["Docker", "AWS"]


@pytest.mark.parametrize("bad", [None, "", "   ", 123, b"bytes"])
def test_never_raises_on_odd_input(bad):
    assert extract_skills_by_keyword(bad) == []


def test_category_of_uses_normalized_names():
    assert category_of("react.js") == "Frontend"
    assert category_of("Postgres") == "Database"
    assert category_of("led the team") == "Other"
    assert category_of("") == "Other"


def test_dictionary_shape():
    assert len(SKILLS) >= 140
    assert set(SKILLS.values()) <= set(CATEGORIES)
    assert all(alias == alias.lower() for alias in SYNONYMS)
    assert all(canonical in SKILLS for canonical in SYNONYMS.values())


def test_synonyms_agree_with_core_normalize():
    assert normalize("JS") == normalize("JavaScript")
    assert normalize("k8s") == normalize("Kubernetes")
    assert normalize("postgres") == normalize("PostgreSQL")


def test_soft_skills_are_found():
    assert "Team Leadership" in extract_skills_by_keyword("Team leadership of 5 engineers, strong communication")
