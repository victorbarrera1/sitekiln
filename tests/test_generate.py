import json

import pytest

from fakes import FakeModelServer
from sitekiln.generate import generate_patch, generate_spec, spec_messages
from sitekiln.offline import draft_spec
from sitekiln.providers import OfflineProvider, OllamaProvider, Provider
from sitekiln.spec import SpecError, validate


class Scripted(Provider):
    name = "scripted"

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def complete(self, messages, schema=None):
        self.calls.append(messages)
        return self.answers.pop(0)


def test_prompt_contains_schema_rules_and_brief():
    system, user = spec_messages("a bakery", "es")
    assert '"oneOf"' in system["content"]
    assert "Never invent reviews" in system["content"]
    assert "a bakery" in user["content"] and '"lang": "es"' in user["content"]


def test_valid_answer_on_first_try():
    good = draft_spec("a bakery")
    out = generate_spec(Scripted([json.dumps(good)]), "a bakery")
    assert out.attempts == 1 and out.value == good


def test_errors_are_sent_back_until_valid():
    good = draft_spec("a bakery")
    bad = json.loads(json.dumps(good))
    bad["theme"]["primary"] = "orange"
    del bad["version"]  # normalised, not an error
    provider = Scripted(["not json at all", "```json\n" + json.dumps(bad) + "\n```", json.dumps(good)])
    logs = []
    out = generate_spec(provider, "a bakery", log=logs.append)
    assert out.attempts == 3
    assert validate(out.value) == []
    feedback = provider.calls[2][-1]["content"]
    assert "/theme/primary" in feedback
    assert len(logs) == 2


def test_gives_up_after_retries():
    with pytest.raises(SpecError):
        generate_spec(Scripted(["{}", "{}"]), "a bakery", retries=1)


def test_last_attempt_does_not_promise_another_try():
    logs = []
    with pytest.raises(SpecError):
        generate_spec(Scripted(["{}", "{}"]), "a bakery", retries=1, log=logs.append)
    assert len(logs) == 1
    logs.clear()
    with pytest.raises(SpecError):
        generate_patch(Scripted(["nope", "nope"]), draft_spec("a bakery"), "x", retries=1, log=logs.append)
    assert len(logs) == 1


def test_offline_provider_needs_no_model():
    out = generate_spec(OfflineProvider(), 'a gym called "Cumbre"')
    assert out.attempts == 0 and out.value["site"]["name"] == "Cumbre"


def test_patch_from_model_with_repair():
    spec = draft_spec("a bakery")
    wrong = {"patch": [{"op": "replace", "path": "/theme/nope", "value": "#000000"}]}
    right = {"patch": [{"op": "replace", "path": "/theme/primary", "value": "#000000"}]}
    provider = Scripted([json.dumps(wrong), json.dumps(right)])
    out = generate_patch(provider, spec, "black buttons")
    assert out.attempts == 2 and out.value == right["patch"]
    assert "does not exist" in provider.calls[1][-1]["content"]


def test_patch_that_breaks_the_spec_is_rejected():
    spec = draft_spec("a bakery")
    breaking = json.dumps([{"op": "remove", "path": "/site/name"}])
    with pytest.raises(SpecError):
        generate_patch(Scripted([breaking, breaking]), spec, "remove the name", retries=1)


def test_end_to_end_through_http():
    good = draft_spec('a dentist called "Sonrisa"', "es")
    with FakeModelServer([json.dumps(good)]) as srv:
        out = generate_spec(OllamaProvider(host=srv.url), "una clínica dental", "es")
    assert out.value["site"]["lang"] == "es"
    assert srv.requests[0]["payload"]["messages"][0]["role"] == "system"
