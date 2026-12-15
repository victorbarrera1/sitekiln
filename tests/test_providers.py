import json
import socket

import pytest

from fakes import FakeModelServer
from sitekiln.providers import (
    OfflineProvider,
    OllamaProvider,
    OpenAICompatProvider,
    ProviderError,
    extract_json,
    make_provider,
)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.parametrize(
    "text,value",
    [
        ('{"a": 1}', {"a": 1}),
        ('```json\n{"a": 1}\n```', {"a": 1}),
        ('Sure! Here it is: {"a": [1, 2]} hope it helps', {"a": [1, 2]}),
        ('[{"op": "remove", "path": "/x"}]', [{"op": "remove", "path": "/x"}]),
    ],
)
def test_extract_json(text, value):
    assert extract_json(text) == value


def test_extract_json_fails_cleanly():
    with pytest.raises(ProviderError):
        extract_json("I cannot do that")


def test_ollama_provider_sends_json_format():
    with FakeModelServer(['{"ok": true}']) as srv:
        out = OllamaProvider(model="qwen2.5:7b", host=srv.url).complete([{"role": "user", "content": "hi"}])
    assert json.loads(out) == {"ok": True}
    req = srv.requests[0]
    assert req["path"] == "/api/chat"
    assert req["payload"]["model"] == "qwen2.5:7b"
    assert req["payload"]["format"] == "json"
    assert req["payload"]["stream"] is False


def test_openai_provider_sends_key_and_json_mode():
    with FakeModelServer(['{"ok": 1}']) as srv:
        p = OpenAICompatProvider(model="m", base_url=srv.url + "/v1", api_key="sk-test")
        assert json.loads(p.complete([{"role": "user", "content": "hi"}])) == {"ok": 1}
    req = srv.requests[0]
    assert req["path"] == "/v1/chat/completions"
    assert req["auth"] == "Bearer sk-test"
    assert req["payload"]["response_format"] == {"type": "json_object"}


def test_openai_provider_retries_without_json_mode():
    answers = [(400, {"error": "response_format is not supported"}), '{"ok": 2}']
    with FakeModelServer(answers) as srv:
        p = OpenAICompatProvider(model="m", base_url=srv.url, api_key="")
        assert json.loads(p.complete([])) == {"ok": 2}
    assert "response_format" not in srv.requests[1]["payload"]
    assert srv.requests[1]["auth"] is None


def test_http_errors_become_provider_errors():
    with FakeModelServer([(500, {"error": "boom"})]) as srv:
        with pytest.raises(ProviderError, match="HTTP 500"):
            OllamaProvider(host=srv.url).complete([])
    with pytest.raises(ProviderError, match="could not reach"):
        OllamaProvider(host=f"http://127.0.0.1:{free_port()}", timeout=2).complete([])


def test_make_provider_explicit(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("SITEKILN_API_KEY", raising=False)
    assert isinstance(make_provider("offline"), OfflineProvider)
    p = make_provider("ollama", "phi4", "localhost:1234")
    assert isinstance(p, OllamaProvider) and p.host == "http://localhost:1234" and p.model == "phi4"
    p = make_provider("openai", "local", "http://localhost:1234/v1")
    assert isinstance(p, OpenAICompatProvider) and p.api_key == ""
    with pytest.raises(ProviderError, match="OPENAI_API_KEY"):
        make_provider("openai")
    with pytest.raises(ProviderError, match="unknown provider"):
        make_provider("gemini")


def test_make_provider_from_env(monkeypatch):
    monkeypatch.setenv("SITEKILN_PROVIDER", "openai")
    monkeypatch.setenv("SITEKILN_MODEL", "gpt-x")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env")
    p = make_provider()
    assert isinstance(p, OpenAICompatProvider) and p.model == "gpt-x" and p.api_key == "sk-env"


def test_auto_uses_ollama_when_running(monkeypatch):
    monkeypatch.delenv("SITEKILN_PROVIDER", raising=False)
    monkeypatch.delenv("SITEKILN_MODEL", raising=False)
    with FakeModelServer([], models=["mistral:7b"]) as srv:
        monkeypatch.setenv("OLLAMA_HOST", srv.url)
        p = make_provider()
    assert isinstance(p, OllamaProvider) and p.model == "mistral:7b"


def test_auto_falls_back_to_offline(monkeypatch):
    monkeypatch.delenv("SITEKILN_PROVIDER", raising=False)
    monkeypatch.setenv("OLLAMA_HOST", f"http://127.0.0.1:{free_port()}")
    assert isinstance(make_provider(), OfflineProvider)
