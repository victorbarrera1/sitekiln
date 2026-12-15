"""The site spec: a small, typed JSON document that describes a whole site.

Language models write this spec, never HTML. Everything here is plain data so
the same schema can be sent to a model (as JSON Schema), checked locally, and
rendered by deterministic templates.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SPEC_VERSION = 1

_TEXT = {"type": "string", "minLength": 1, "maxLength": 400}
_SHORT = {"type": "string", "minLength": 1, "maxLength": 120}
_LONG = {"type": "string", "minLength": 1, "maxLength": 2000}
_COLOR = {"type": "string", "pattern": r"^#[0-9a-fA-F]{6}$"}
_HREF = {
    "type": "string",
    "minLength": 1,
    "maxLength": 500,
    "pattern": r"^(https?://|mailto:|tel:|#|/|[a-z0-9][a-z0-9-]*(\.html)?(#[A-Za-z0-9_-]+)?$)",
}
_LINK = {
    "type": "object",
    "required": ["label", "href"],
    "additionalProperties": False,
    "properties": {"label": _SHORT, "href": _HREF},
}
_IMAGE = {
    "type": "object",
    "required": ["src", "alt"],
    "additionalProperties": False,
    "properties": {
        "src": {"type": "string", "minLength": 1, "maxLength": 500},
        "alt": {"type": "string", "maxLength": 300},
        "decorative": {"type": "boolean"},
    },
}


def _section(props: dict[str, Any], required: list[str]) -> dict[str, Any]:
    base = {"id": {"type": "string", "pattern": r"^[a-z][a-z0-9-]{0,40}$"}}
    base.update(props)
    return {
        "type": "object",
        "required": required,
        "additionalProperties": False,
        "properties": base,
    }


SECTION_SCHEMAS: dict[str, dict[str, Any]] = {
    "hero": _section(
        {
            "heading": _SHORT,
            "subheading": _TEXT,
            "cta": _LINK,
            "secondary_cta": _LINK,
            "image": _IMAGE,
        },
        ["heading"],
    ),
    "features": _section(
        {
            "heading": _SHORT,
            "intro": _TEXT,
            "items": {
                "type": "array",
                "minItems": 1,
                "maxItems": 12,
                "items": {
                    "type": "object",
                    "required": ["title", "text"],
                    "additionalProperties": False,
                    "properties": {"title": _SHORT, "text": _TEXT},
                },
            },
        },
        ["heading", "items"],
    ),
    "text": _section(
        {
            "heading": _SHORT,
            "paragraphs": {"type": "array", "minItems": 1, "maxItems": 20, "items": _LONG},
        },
        ["heading", "paragraphs"],
    ),
    "pricing": _section(
        {
            "heading": _SHORT,
            "intro": _TEXT,
            "plans": {
                "type": "array",
                "minItems": 1,
                "maxItems": 6,
                "items": {
                    "type": "object",
                    "required": ["name", "price", "features"],
                    "additionalProperties": False,
                    "properties": {
                        "name": _SHORT,
                        "price": _SHORT,
                        "period": _SHORT,
                        "highlight": {"type": "boolean"},
                        "features": {"type": "array", "minItems": 1, "maxItems": 15, "items": _SHORT},
                        "cta": _LINK,
                    },
                },
            },
        },
        ["heading", "plans"],
    ),
    "faq": _section(
        {
            "heading": _SHORT,
            "items": {
                "type": "array",
                "minItems": 1,
                "maxItems": 30,
                "items": {
                    "type": "object",
                    "required": ["question", "answer"],
                    "additionalProperties": False,
                    "properties": {"question": _TEXT, "answer": _LONG},
                },
            },
        },
        ["heading", "items"],
    ),
    "testimonials": _section(
        {
            "heading": _SHORT,
            "items": {
                "type": "array",
                "minItems": 1,
                "maxItems": 12,
                "items": {
                    "type": "object",
                    "required": ["quote", "author"],
                    "additionalProperties": False,
                    "properties": {"quote": _TEXT, "author": _SHORT, "role": _SHORT},
                },
            },
        },
        ["heading", "items"],
    ),
    "gallery": _section(
        {
            "heading": _SHORT,
            "images": {"type": "array", "minItems": 1, "maxItems": 24, "items": _IMAGE},
        },
        ["heading", "images"],
    ),
    "contact": _section(
        {
            "heading": _SHORT,
            "text": _TEXT,
            "email": {"type": "string", "pattern": r"^[^@\s]+@[^@\s]+\.[^@\s]+$"},
            "phone": _SHORT,
            "address": _TEXT,
            "hours": {"type": "array", "maxItems": 14, "items": _SHORT},
            "form_action": _HREF,
        },
        ["heading"],
    ),
    "cta": _section(
        {"heading": _SHORT, "text": _TEXT, "button": _LINK},
        ["heading", "button"],
    ),
}

SECTION_TYPES = tuple(SECTION_SCHEMAS)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["version", "site", "theme", "pages"],
    "additionalProperties": False,
    "properties": {
        "version": {"type": "integer", "enum": [SPEC_VERSION]},
        "site": {
            "type": "object",
            "required": ["name", "description", "lang"],
            "additionalProperties": False,
            "properties": {
                "name": _SHORT,
                "description": {"type": "string", "minLength": 1, "maxLength": 300},
                "lang": {"type": "string", "pattern": r"^[a-z]{2,3}(-[A-Za-z]{2,4})?$"},
                "url": {"type": "string", "pattern": r"^https?://"},
                "footer": _TEXT,
            },
        },
        "theme": {
            "type": "object",
            "required": ["primary", "background", "text"],
            "additionalProperties": False,
            "properties": {
                "primary": _COLOR,
                "background": _COLOR,
                "text": _COLOR,
                "font": {"type": "string", "enum": ["sans", "serif", "mono", "rounded"]},
                "radius": {"type": "integer", "minimum": 0, "maximum": 32},
            },
        },
        "pages": {
            "type": "array",
            "minItems": 1,
            "maxItems": 20,
            "items": {
                "type": "object",
                "required": ["slug", "title", "sections"],
                "additionalProperties": False,
                "properties": {
                    "slug": {"type": "string", "pattern": r"^[a-z0-9][a-z0-9-]{0,40}$"},
                    "title": _SHORT,
                    "nav_label": _SHORT,
                    "description": {"type": "string", "minLength": 1, "maxLength": 300},
                    "sections": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 30,
                        "items": {"x-tagged": "type", "variants": SECTION_SCHEMAS},
                    },
                },
            },
        },
    },
}

GENERIC_LINK_TEXT = {
    "click here",
    "here",
    "read more",
    "more",
    "learn more",
    "link",
    "this link",
    "haz clic aquí",
    "haga clic aquí",
    "clic aquí",
    "aquí",
    "más",
    "leer más",
    "ver más",
    "cliquez ici",
    "ici",
    "clique aqui",
    "aqui",
    "saiba mais",
}

_BAD_ALT = re.compile(
    r"^(image|img|photo|picture|foto|imagen|graphic|icon)(\s*\d*)$|\.(png|jpe?g|gif|webp|svg|avif)$", re.I
)


@dataclass(frozen=True)
class Issue:
    """A problem found in a spec. ``path`` is a JSON Pointer."""

    path: str
    message: str
    level: str = "error"

    def __str__(self) -> str:
        return f"{self.level}: {self.path or '/'}: {self.message}"


class SpecError(ValueError):
    """Raised when a spec cannot be used."""

    def __init__(self, issues: list[Issue]):
        self.issues = issues
        lines = "\n".join(f"  - {i}" for i in issues[:20])
        more = f"\n  ... and {len(issues) - 20} more" if len(issues) > 20 else ""
        super().__init__(f"the site spec is not valid:\n{lines}{more}")


def _escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
}


def _check(value: Any, schema: dict[str, Any], path: str, out: list[Issue]) -> None:
    if "x-tagged" in schema:
        key = schema["x-tagged"]
        variants = schema["variants"]
        if not isinstance(value, dict):
            out.append(Issue(path, "must be an object"))
            return
        tag = value.get(key)
        if tag not in variants:
            out.append(Issue(f"{path}/{key}", f"must be one of: {', '.join(variants)}"))
            return
        rest = {k: v for k, v in value.items() if k != key}
        _check(rest, variants[tag], path, out)
        return

    kind = schema.get("type")
    if kind == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            out.append(Issue(path, "must be an integer"))
            return
        if "minimum" in schema and value < schema["minimum"]:
            out.append(Issue(path, f"must be at least {schema['minimum']}"))
        if "maximum" in schema and value > schema["maximum"]:
            out.append(Issue(path, f"must be at most {schema['maximum']}"))
    elif kind in _TYPES:
        if not isinstance(value, _TYPES[kind]) or (kind != "boolean" and isinstance(value, bool)):
            out.append(Issue(path, f"must be {'an' if kind[0] in 'ao' else 'a'} {kind}"))
            return

    if "enum" in schema and value not in schema["enum"]:
        out.append(Issue(path, f"must be one of: {', '.join(map(str, schema['enum']))}"))

    if kind == "string":
        if len(value.strip()) < schema.get("minLength", 0):
            out.append(Issue(path, "must not be empty"))
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            out.append(Issue(path, f"must be at most {schema['maxLength']} characters"))
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append(Issue(path, f"has an invalid format: {value!r}"))
    elif kind == "array":
        if len(value) < schema.get("minItems", 0):
            out.append(Issue(path, f"needs at least {schema['minItems']} item(s)"))
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            out.append(Issue(path, f"allows at most {schema['maxItems']} items"))
        for i, item in enumerate(value):
            _check(item, schema["items"], f"{path}/{i}", out)
    elif kind == "object":
        for key in schema.get("required", []):
            if key not in value:
                out.append(Issue(f"{path}/{_escape(key)}", "is required"))
        props = schema.get("properties", {})
        for key, item in value.items():
            sub = f"{path}/{_escape(key)}"
            if key in props:
                _check(item, props[key], sub, out)
            elif schema.get("additionalProperties") is False:
                out.append(Issue(sub, "is not a known field"))


def _walk_links(node: Any, path: str):
    if isinstance(node, dict):
        if set(node) >= {"label", "href"} and isinstance(node.get("label"), str):
            yield path, node
        for key, value in node.items():
            yield from _walk_links(value, f"{path}/{_escape(key)}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk_links(value, f"{path}/{i}")


def _walk_images(node: Any, path: str):
    if isinstance(node, dict):
        if "src" in node and "alt" in node:
            yield path, node
        for key, value in node.items():
            yield from _walk_images(value, f"{path}/{_escape(key)}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk_images(value, f"{path}/{i}")


def _semantic_checks(spec: dict[str, Any], out: list[Issue]) -> None:
    pages = spec.get("pages", [])
    slugs = [p.get("slug") for p in pages if isinstance(p, dict)]
    seen: set[str] = set()
    for i, slug in enumerate(slugs):
        if slug in seen:
            out.append(Issue(f"/pages/{i}/slug", f"duplicate page slug {slug!r}"))
        seen.add(slug)
    if slugs and "index" not in slugs:
        out.append(Issue("/pages", "one page must have the slug 'index' (the home page)"))

    anchors: dict[str, set[str]] = {}
    for i, page in enumerate(pages):
        if not isinstance(page, dict):
            continue
        ids: set[str] = set()
        for j, section in enumerate(page.get("sections", [])):
            if isinstance(section, dict) and isinstance(section.get("id"), str):
                if section["id"] in ids:
                    out.append(Issue(f"/pages/{i}/sections/{j}/id", f"duplicate section id {section['id']!r}"))
                ids.add(section["id"])
        anchors[str(page.get("slug"))] = ids

    for path, link in _walk_links(spec.get("pages", []), "/pages"):
        label = link["label"].strip().lower().rstrip(".!")
        if label in GENERIC_LINK_TEXT:
            out.append(Issue(f"{path}/label", f"link text {link['label']!r} does not say where it goes"))
        href = link.get("href")
        if isinstance(href, str) and re.match(r"^[a-z0-9][a-z0-9-]*(\.html)?(#|$)", href):
            slug = href.split("#")[0].removesuffix(".html")
            if slug not in anchors:
                out.append(Issue(f"{path}/href", f"links to a page that does not exist: {slug!r}"))

    for path, image in _walk_images(spec.get("pages", []), "/pages"):
        alt = image.get("alt", "")
        if image.get("decorative") is True:
            continue
        if not isinstance(alt, str) or not alt.strip():
            out.append(Issue(f"{path}/alt", 'needs alt text (or set "decorative": true)'))
        elif _BAD_ALT.search(alt.strip()):
            out.append(Issue(f"{path}/alt", f"alt text {alt!r} does not describe the image"))


def validate(spec: Any) -> list[Issue]:
    """Return every problem in ``spec``. An empty list means the spec is valid."""
    out: list[Issue] = []
    _check(spec, SCHEMA, "", out)
    if isinstance(spec, dict) and isinstance(spec.get("pages"), list):
        _semantic_checks(spec, out)
    return out


def ensure_valid(spec: Any) -> dict[str, Any]:
    issues = [i for i in validate(spec) if i.level == "error"]
    if issues:
        raise SpecError(issues)
    return spec


def to_json_schema() -> dict[str, Any]:
    """Export the schema as standard JSON Schema (draft 2020-12)."""

    def convert(node: Any) -> Any:
        if isinstance(node, dict):
            if "x-tagged" in node:
                key = node["x-tagged"]
                variants = []
                for name, sub in node["variants"].items():
                    sub = convert(sub)
                    sub["properties"] = {key: {"const": name}, **sub["properties"]}
                    sub["required"] = [key, *sub["required"]]
                    variants.append(sub)
                return {"oneOf": variants}
            return {k: convert(v) for k, v in node.items()}
        if isinstance(node, list):
            return [convert(v) for v in node]
        return node

    schema = convert(copy.deepcopy(SCHEMA))
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "sitekiln site spec",
        **schema,
    }


def load(path: str | Path) -> dict[str, Any]:
    text = Path(path).read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise SpecError([Issue("", f"not valid JSON (line {exc.lineno}, column {exc.colno}): {exc.msg}")]) from exc


def dump(spec: dict[str, Any]) -> str:
    return json.dumps(spec, indent=2, ensure_ascii=False) + "\n"


def save(spec: dict[str, Any], path: str | Path) -> None:
    Path(path).write_text(dump(spec), encoding="utf-8", newline="\n")
