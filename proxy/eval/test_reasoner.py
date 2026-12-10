"""Regression tests for the current Agent decision contract, replacing the removed reasoner module."""

import json
from types import SimpleNamespace

import pytest

from proxy.agent import agent as agent_module


@pytest.mark.parametrize("decision", [None, [], {"status": "unknown"}, {"status": "pii_required"}, {"status": "continue", "action": []}, {"status": "continue", "action": {"action": "fill", "value": 12}}, {"status": "continue", "action": {"action": "fill", "value": "Jane Doe"}}])
def test_invalid_or_fabricated_decision_requests_user(decision):
    agent = object.__new__(agent_module.Agent)
    assert agent.validate_decision(decision, {}) == {"status": "needs_user"}


def test_provider_response_is_validated(monkeypatch):
    proposal = {"status": "continue", "action": {"action": "fill", "element_id": "name", "value": "Jane Doe"}}
    response = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(proposal)))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: response)))
    monkeypatch.setattr(agent_module, "Groq", lambda **kwargs: client)
    agent = agent_module.Agent(None, None, "Complete a demo form")
    assert agent.decide({"elements": []}) == {"status": "needs_user"}


def test_sensitive_decision_requires_field_identity():
    agent = object.__new__(agent_module.Agent)
    decision = {"status": "pii_required", "field_id": "dob"}
    assert agent.validate_decision(decision, {}) == decision
