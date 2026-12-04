import os

import pytest

# Tests never call the real LLM: point settings at a dummy URL before the app is imported.
os.environ["LLM_BASE_URL"] = "http://llm.test"
os.environ["LLM_CHAOS_MODE"] = "off"
os.environ["LLM_MAX_RETRIES"] = "3"


@pytest.fixture(autouse=True)
def _fresh_settings():
    from app.core.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
