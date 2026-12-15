"""Ask a model for a spec (or a patch), check it, and send the errors back until it is valid."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sitekiln import offline
from sitekiln.patch import PatchError, apply_patch
from sitekiln.providers import OfflineProvider, Provider, ProviderError, extract_json
from sitekiln.spec import SPEC_VERSION, Issue, SpecError, to_json_schema, validate

RULES = """Rules:
- Answer with JSON only. No HTML, no Markdown, no comments.
- You write content, never code: sitekiln renders the HTML itself.
- Never invent reviews, testimonials, prices, phone numbers, addresses or awards. If the brief does not give one, leave the field out or use an obvious placeholder such as hello@example.com.
- Every image needs alt text that says what the image shows, or "decorative": true.
- Link labels must say where they go ("See the menu", not "Click here").
- Internal links use a page slug ("contact") or an anchor ("#pricing"). One page must have the slug "index".
- Colours are #rrggbb. Pick a palette that fits the brief; sitekiln will fix contrast if needed.
- Write in the language given by "lang"."""

Log = Callable[[str], None]


@dataclass
class Outcome:
    value: Any
    attempts: int
    issues: list[Issue] = field(default_factory=list)


def _schema_text() -> str:
    return json.dumps(to_json_schema(), separators=(",", ":"), ensure_ascii=False)


def _example() -> str:
    return json.dumps(offline.draft_spec('A bakery called "Example Bakery"', "en"), ensure_ascii=False)


def spec_messages(brief: str, lang: str | None) -> list[dict[str, str]]:
    system = (
        "You design small websites for sitekiln, a static site generator. You return a site spec as JSON "
        "that follows this JSON Schema:\n"
        + _schema_text()
        + "\n\n"
        + RULES
        + "\n\nExample of a valid spec (for format only, do not copy its content):\n"
        + _example()
    )
    lang_line = (
        f'Use "lang": "{lang}".' if lang else 'Use the language the brief is written in for "lang" and all text.'
    )
    user = f"Brief:\n{brief.strip()}\n\n{lang_line}\nReturn the complete site spec JSON."
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def patch_messages(spec: dict[str, Any], instruction: str) -> list[dict[str, str]]:
    system = (
        'You edit sitekiln site specs. You answer with a JSON object {"patch": [...]} where the list is a '
        "JSON Patch (RFC 6902) that applies the requested change to the current spec. Change as little as "
        "possible. The patched spec must still follow this JSON Schema:\n" + _schema_text() + "\n\n" + RULES
    )
    user = (
        "Current spec:\n"
        + json.dumps(spec, ensure_ascii=False)
        + f'\n\nRequested change:\n{instruction.strip()}\n\nReturn only {{"patch": [...]}}.'
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _normalize(spec: Any) -> Any:
    if isinstance(spec, dict):
        spec.setdefault("version", SPEC_VERSION)
        theme = spec.get("theme")
        if isinstance(theme, dict):
            for key in ("primary", "background", "text"):
                if isinstance(theme.get(key), str):
                    theme[key] = theme[key].strip().lower()
    return spec


def _feedback(issues: list[Issue]) -> str:
    lines = "\n".join(f"- {i.path or '/'}: {i.message}" for i in issues[:25])
    return f"The JSON has these problems:\n{lines}\nFix them and answer with the complete corrected JSON only."


def generate_spec(
    provider: Provider,
    brief: str,
    lang: str | None = None,
    retries: int = 2,
    log: Log | None = None,
) -> Outcome:
    """Draft a valid spec for ``brief``. Raises ``SpecError`` if the model never gets it right."""
    log = log or (lambda _msg: None)
    if isinstance(provider, OfflineProvider):
        spec = offline.draft_spec(brief, lang)
        return Outcome(spec, 0, validate(spec))

    messages = spec_messages(brief, lang)
    issues: list[Issue] = []
    for attempt in range(1, retries + 2):
        answer = provider.complete(messages)
        try:
            spec = _normalize(extract_json(answer))
            issues = [i for i in validate(spec) if i.level == "error"]
        except ProviderError as exc:
            spec, issues = None, [Issue("", str(exc))]
        if not issues:
            return Outcome(spec, attempt, validate(spec))
        if attempt > retries:
            break
        log(f"attempt {attempt}: {len(issues)} problem(s) in the spec, asking the model to fix them")
        messages = messages + [
            {"role": "assistant", "content": answer},
            {"role": "user", "content": _feedback(issues)},
        ]
    raise SpecError(issues)


def generate_patch(
    provider: Provider,
    spec: dict[str, Any],
    instruction: str,
    retries: int = 2,
    log: Log | None = None,
) -> Outcome:
    """Turn ``instruction`` into a JSON Patch whose result is a valid spec."""
    log = log or (lambda _msg: None)
    if isinstance(provider, OfflineProvider):
        ops = offline.draft_patch(spec, instruction)
        result = apply_patch(spec, ops)
        issues = [i for i in validate(result) if i.level == "error"]
        if issues:
            raise SpecError(issues)
        return Outcome(ops, 0)

    messages = patch_messages(spec, instruction)
    issues: list[Issue] = []
    for attempt in range(1, retries + 2):
        answer = provider.complete(messages)
        try:
            data = extract_json(answer)
            ops = data.get("patch") if isinstance(data, dict) else data
            result = apply_patch(spec, ops)
            issues = [i for i in validate(result) if i.level == "error"]
        except (ProviderError, PatchError) as exc:
            ops, issues = None, [Issue("", str(exc))]
        if not issues:
            return Outcome(ops, attempt)
        if attempt > retries:
            break
        log(f"attempt {attempt}: the edit does not apply cleanly, asking the model to fix it")
        messages = messages + [
            {"role": "assistant", "content": answer},
            {"role": "user", "content": _feedback(issues).replace("complete corrected JSON", '{"patch": [...]}')},
        ]
    raise SpecError(issues)
