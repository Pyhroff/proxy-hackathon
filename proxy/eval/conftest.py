"""Security regression tests must never call a live LLM provider."""

import pytest


@pytest.fixture(autouse=True)
def no_live_provider(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
