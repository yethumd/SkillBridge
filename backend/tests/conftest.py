import os
import tempfile

import pytest

# Tests never call the real LLM: point settings at a dummy URL before the app is imported.
os.environ["LLM_BASE_URL"] = "http://llm.test"
os.environ["LLM_CHAOS_MODE"] = "off"
os.environ["LLM_MAX_RETRIES"] = "3"
# Auth: a test secret and a throwaway database, never the developer's .env values.
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 40
os.environ["AUTH_DB_PATH"] = os.path.join(tempfile.mkdtemp(prefix="skillbridge-test-"), "auth.db")
os.environ["RECRUITER_INVITE_CODE"] = "TEST-INVITE"
os.environ["DEMO_PASSWORD"] = ""


@pytest.fixture(autouse=True)
def _fresh_settings():
    from app.core.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _signed_in(request):
    """Feature tests run as a signed-in user with the right role for the endpoint they call.

    Tests marked `real_auth` (tests/test_auth.py) use the real token checks instead.
    """
    from fastapi import Request

    from app.core.deps import get_current_user
    from app.main import app
    from app.schemas.auth import User

    if request.node.get_closest_marker("real_auth"):
        yield
        return

    def fake_user(req: Request) -> User:
        role = "recruiter" if req.url.path.startswith("/api/recruiter") else "applicant"
        return User(id=0, full_name="Test User", email="test@example.com", role=role)

    app.dependency_overrides[get_current_user] = fake_user
    yield
    app.dependency_overrides.pop(get_current_user, None)


def pytest_configure(config):
    config.addinivalue_line("markers", "real_auth: use real authentication instead of a signed-in test user")
