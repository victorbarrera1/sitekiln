"""Model providers: local first, bring your own key, never a hosted service of ours.

* ``offline``  – no model at all; a deterministic drafter (see ``offline.py``).
* ``ollama``   – a model running on your machine through Ollama.
* ``openai``   – any OpenAI-compatible endpoint: LM Studio, llama.cpp server,
                 vLLM, OpenRouter, OpenAI itself. You bring the URL and key.
* ``auto``     – Ollama if it is running locally, otherwise offline.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

DEFAULT_OLLAMA = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "llama3.1:8b"


class ProviderError(RuntimeError):
    pass


def _post(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:500]
        raise ProviderError(f"{url} answered HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise ProviderError(f"could not reach {url}: {exc.reason}") from exc
    except (TimeoutError, OSError) as exc:
        raise ProviderError(f"request to {url} failed: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ProviderError(f"{url} did not answer with JSON") from exc


class Provider:
    name = "provider"
    model = ""

    def complete(self, messages: list[dict[str, str]], schema: dict[str, Any] | None = None) -> str:
        raise NotImplementedError

    def describe(self) -> str:
        return f"{self.name} ({self.model})" if self.model else self.name


@dataclass
class OllamaProvider(Provider):
    model: str = DEFAULT_OLLAMA_MODEL
    host: str = DEFAULT_OLLAMA
    timeout: float = 300.0
    temperature: float = 0.2
    name = "ollama"

    def complete(self, messages: list[dict[str, str]], schema: dict[str, Any] | None = None) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": schema if schema is not None else "json",
            "options": {"temperature": self.temperature},
        }
        data = _post(self.host.rstrip("/") + "/api/chat", payload, {}, self.timeout)
        try:
            return data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise ProviderError(f"unexpected answer from Ollama: {str(data)[:300]}") from exc


@dataclass
class OpenAICompatProvider(Provider):
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    timeout: float = 300.0
    temperature: float = 0.2
    name = "openai"

    def complete(self, messages: list[dict[str, str]], schema: dict[str, Any] | None = None) -> str:
        url = self.base_url.rstrip("/") + "/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "response_format": {"type": "json_object"},
        }
        try:
            data = _post(url, payload, headers, self.timeout)
        except ProviderError as exc:
            if "HTTP 400" not in str(exc) or "response_format" not in str(exc):
                raise
            payload.pop("response_format")
            data = _post(url, payload, headers, self.timeout)
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"unexpected answer from {url}: {str(data)[:300]}") from exc


class OfflineProvider(Provider):
    """No model: sitekiln drafts the spec itself from keywords in the brief."""

    name = "offline"

    def complete(self, messages: list[dict[str, str]], schema: dict[str, Any] | None = None) -> str:
        raise ProviderError("the offline provider does not call a model")


def _ollama_up(host: str) -> list[str] | None:
    try:
        with urllib.request.urlopen(host.rstrip("/") + "/api/tags", timeout=0.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return [m.get("name", "") for m in data.get("models", [])]
    except Exception:
        return None


def make_provider(
    name: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    timeout: float | None = None,
) -> Provider:
    """Build a provider from arguments, then environment variables, then defaults."""
    env = os.environ
    name = (name or env.get("SITEKILN_PROVIDER") or "auto").lower()
    model = model or env.get("SITEKILN_MODEL")
    timeout = timeout or float(env.get("SITEKILN_TIMEOUT", "300"))

    if name == "auto":
        host = base_url or env.get("OLLAMA_HOST") or DEFAULT_OLLAMA
        if not host.startswith("http"):
            host = "http://" + host
        models = _ollama_up(host)
        if models:
            chosen = model if model else (DEFAULT_OLLAMA_MODEL if DEFAULT_OLLAMA_MODEL in models else models[0])
            return OllamaProvider(model=chosen, host=host, timeout=timeout)
        return OfflineProvider()
    if name == "offline":
        return OfflineProvider()
    if name == "ollama":
        host = base_url or env.get("OLLAMA_HOST") or DEFAULT_OLLAMA
        if not host.startswith("http"):
            host = "http://" + host
        return OllamaProvider(model=model or DEFAULT_OLLAMA_MODEL, host=host, timeout=timeout)
    if name in ("openai", "openai-compatible"):
        key = api_key or env.get("SITEKILN_API_KEY") or env.get("OPENAI_API_KEY") or ""
        url = base_url or env.get("SITEKILN_BASE_URL") or env.get("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        if "api.openai.com" in url and not key:
            raise ProviderError("set OPENAI_API_KEY (or SITEKILN_API_KEY) to use the openai provider")
        return OpenAICompatProvider(model=model or "gpt-4o-mini", base_url=url, api_key=key, timeout=timeout)
    raise ProviderError(f"unknown provider {name!r}; use auto, offline, ollama or openai")


def extract_json(text: str) -> Any:
    """Pull the first JSON value out of a model answer (fences and chatter allowed)."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch in "{[":
            try:
                value, _ = decoder.raw_decode(text[i:])
                return value
            except json.JSONDecodeError:
                continue
    raise ProviderError("the model did not answer with JSON")
