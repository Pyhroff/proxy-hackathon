"""Regression tests for the current Agent loop (mock browser, no provider calls)."""

import json
from types import SimpleNamespace

import pytest

from proxy.agent import agent as agent_module
from proxy.agent.actions import ActionExecutor


class FakeElement:
    def __init__(self, failures=0):
        self.failures = failures
        self.values = []

    def fill(self, value):
        self.values.append(value)
        if len(self.values) <= self.failures:
            raise RuntimeError(f"Browser echoed a rejected value: {value}")


def make_agent(monkeypatch, failures):
    monkeypatch.setattr(agent_module, "Groq", lambda **kwargs: object())
    element = FakeElement(failures)
    page = SimpleNamespace(
        url="https://benefits-demo.local/application",
        content=lambda: '<input id="dob" type="text">',
        locator=lambda _: SimpleNamespace(inner_text=lambda: ""),
    )
    browser = SimpleNamespace(page=page)
    perception = SimpleNamespace(
        browser=browser, element_map={"dob": element},
        perceive=lambda: {"elements": [{"id": "dob", "type": "text"}]},
    )
    executor = ActionExecutor(browser, perception)
    return agent_module.Agent(perception, executor, "Complete demo form"), element


@pytest.mark.parametrize("resume", [False, True])
@pytest.mark.parametrize("gate_driven", [False, True])
@pytest.mark.parametrize("failures", [0, 1])
def test_pii_fill_retry_is_redacted_and_only_success_marks_completed(monkeypatch, capsys, resume, gate_driven, failures):
    agent, element = make_agent(monkeypatch, failures)
    if gate_driven:
        decision = {"status": "continue", "action": {"action": "fill", "element_id": "dob", "value": "MODEL_PLACEHOLDER"}}
    else:
        decision = {"status": "pii_required", "field_id": "dob", "text": "Date of birth", "mask": False}
    decisions = iter([decision] * (failures + 1) + [{"status": "completed"}])
    monkeypatch.setattr(agent, "decide", lambda *_: next(decisions))
    events = []
    synthetic_values = ["SYNTHETIC_REJECTED_VALUE", "SYNTHETIC_REPLACEMENT"][:failures + 1]
    supplied = iter(synthetic_values)
    already_marked = []

    def callback(event):
        events.append(event)
        if event["type"] == "pii_required":
            already_marked.append("dob" in agent.human_supplied_fields)
            agent.set_pii(next(supplied, None))

    if resume:
        completed = agent.continue_from_state(agent.perception.perceive(), callback)
    else:
        completed = agent.run_with_callback(callback)
    assert completed is True
    assert element.values == synthetic_values
    assert not any(already_marked)
    assert agent.human_supplied_fields == {"dob"}
    assert [record["result"]["success"] for record in agent.action_history] == [False] * failures + [True]
    assert len([event for event in events if event["type"] == "pii_required"]) == failures + 1
    assert len([event for event in events if event.get("success") is False]) == failures
    captures = capsys.readouterr()
    report = json.dumps(events) + json.dumps(agent.action_history) + captures.out + captures.err
    for value in synthetic_values + ["MODEL_PLACEHOLDER"]:
        assert value not in report


def test_cancelled_pii_does_not_fill(monkeypatch):
    agent, element = make_agent(monkeypatch, 0)
    monkeypatch.setattr(agent, "decide", lambda *_: {"status": "pii_required", "field_id": "dob"})
    monkeypatch.setattr(agent, "wait_for_pii", lambda: None)
    assert agent.run_with_callback() is False
    assert not element.values
    assert not agent.human_supplied_fields


def test_repeated_failure_respects_step_limit(monkeypatch):
    agent, element = make_agent(monkeypatch, 10)
    agent.max_steps = 2
    monkeypatch.setattr(agent, "decide", lambda *_: {"status": "pii_required", "field_id": "dob"})
    monkeypatch.setattr(agent, "wait_for_pii", lambda: "SYNTHETIC_VALUE")
    assert agent.run_with_callback() is False
    assert len(element.values) == 2
    assert not agent.human_supplied_fields
