"""A fast, dependency-free accessibility audit for static HTML.

It checks the WCAG 2.2 Level A failures that show up most in generated sites:
missing language, titles, alt text, form labels, link and button names,
heading order, zoom blocking and unreadable inline colours. It works on any
HTML, not only on sites built by sitekiln, so it can be used as a CI gate for
pages written by hand or by other tools.

It is a static check: it cannot see colours set in stylesheets, scripts that
change the page, or problems that need a human (like whether alt text is
accurate). A clean report is a floor, not a certificate.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path

from sitekiln.spec import GENERIC_LINK_TEXT
from sitekiln.theme import contrast

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
NAMED_CONTAINERS = {"a", "button", "label", "title", "h1", "h2", "h3", "h4", "h5", "h6", "summary"}


@dataclass
class Finding:
    file: str
    line: int
    level: str  # "error" or "warning"
    rule: str
    message: str
    wcag: str = ""

    def as_text(self) -> str:
        ref = f" [WCAG {self.wcag}]" if self.wcag else ""
        return f"{self.file}:{self.line}: {self.level}: {self.message} ({self.rule}){ref}"

    def as_github(self) -> str:
        msg = self.message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        return f"::{self.level} file={self.file},line={self.line},title=sitekiln {self.rule}::{msg}"


@dataclass
class _Open:
    tag: str
    line: int
    attrs: dict[str, str]
    text: str = ""


def _hex(value: str) -> str | None:
    value = value.strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", value)
    if not m:
        named = {"white": "#ffffff", "black": "#000000"}
        return named.get(value)
    h = m.group(1)
    return "#" + ("".join(c * 2 for c in h) if len(h) == 3 else h)


def _style(attrs: dict[str, str]) -> dict[str, str]:
    out = {}
    for decl in attrs.get("style", "").split(";"):
        if ":" in decl:
            k, v = decl.split(":", 1)
            out[k.strip().lower()] = v.strip().removesuffix("!important").strip()
    return out


class _Auditor(HTMLParser):
    def __init__(self, file: str):
        super().__init__(convert_charrefs=True)
        self.file = file
        self.findings: list[Finding] = []
        self.stack: list[_Open] = []
        self.html_lang: str | None = None
        self.saw_html = False
        self.title_text: str | None = None
        self.viewport: str | None = None
        self.ids: dict[str, int] = {}
        self.label_for: set[str] = set()
        self.fields: list[tuple[str, int, dict[str, str], bool]] = []
        self.headings: list[tuple[int, int]] = []
        self.has_main = False

    # -- helpers ---------------------------------------------------------
    def add(self, line: int, level: str, rule: str, message: str, wcag: str = "") -> None:
        self.findings.append(Finding(self.file, line, level, rule, message, wcag))

    def _inside(self, tag: str) -> bool:
        return any(o.tag == tag for o in self.stack)

    def _feed_text(self, text: str) -> None:
        for o in self.stack:
            if o.tag in NAMED_CONTAINERS:
                o.text += text

    # -- parser hooks ------------------------------------------------------
    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = {k.lower(): (v or "") for k, v in attrs_list}
        line = self.getpos()[0]

        if "id" in attrs and attrs["id"]:
            if attrs["id"] in self.ids:
                self.add(
                    line,
                    "warning",
                    "duplicate-id",
                    f"id {attrs['id']!r} is already used on line {self.ids[attrs['id']]}",
                )
            else:
                self.ids[attrs["id"]] = line

        tabindex = attrs.get("tabindex", "")
        if tabindex.lstrip("-").isdigit() and int(tabindex) > 0:
            self.add(
                line, "warning", "positive-tabindex", "tabindex greater than 0 changes the keyboard order", "2.4.3"
            )

        style = _style(attrs)
        fg = _hex(style.get("color", ""))
        bg = _hex(style.get("background-color", style.get("background", "")))
        if fg and bg and contrast(fg, bg) < 4.5:
            self.add(
                line,
                "error",
                "contrast",
                f"text {fg} on {bg} has {contrast(fg, bg):.2f}:1 contrast, needs 4.5:1",
                "1.4.3",
            )

        if tag == "html":
            self.saw_html = True
            self.html_lang = attrs.get("lang", "").strip()
        elif tag == "meta" and attrs.get("name", "").lower() == "viewport":
            self.viewport = attrs.get("content", "")
        elif tag == "main" or attrs.get("role") == "main":
            self.has_main = True
        elif tag == "img":
            if "alt" not in attrs and attrs.get("role") not in ("presentation", "none") and "aria-label" not in attrs:
                self.add(line, "error", "img-alt", f"image {attrs.get('src', '')!r} has no alt attribute", "1.1.1")
            else:
                alt = attrs.get("alt", "").strip()
                if alt and re.search(r"\.(png|jpe?g|gif|webp|svg|avif)$", alt, re.I):
                    self.add(line, "warning", "img-alt-filename", f"alt text {alt!r} looks like a file name", "1.1.1")
                for o in self.stack:
                    if o.tag in ("a", "button"):
                        o.text += " " + alt
        elif tag in ("input", "select", "textarea"):
            kind = attrs.get("type", "text").lower()
            if not (tag == "input" and kind in ("hidden", "submit", "reset", "button", "image")):
                named = bool(
                    attrs.get("aria-label", "").strip()
                    or attrs.get("aria-labelledby", "").strip()
                    or attrs.get("title", "").strip()
                    or self._inside("label")
                )
                self.fields.append((attrs.get("id", ""), line, attrs, named))
            if tag == "input" and kind == "image" and not attrs.get("alt", "").strip():
                self.add(line, "error", "input-image-alt", "image button has no alt text", "1.1.1")
        elif tag == "label" and attrs.get("for"):
            self.label_for.add(attrs["for"])
        elif tag == "iframe" and not attrs.get("title", "").strip():
            self.add(line, "error", "frame-title", "iframe has no title", "4.1.2")
        elif re.fullmatch(r"h[1-6]", tag):
            self.headings.append((int(tag[1]), line))

        if tag not in VOID:
            self.stack.append(_Open(tag, line, attrs))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1].tag == tag:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i].tag == tag:
                node = self.stack[i]
                del self.stack[i:]
                self._close(node)
                return

    def handle_data(self, data: str) -> None:
        self._feed_text(data)

    def _accessible_name(self, node: _Open) -> str:
        return (node.attrs.get("aria-label") or node.attrs.get("aria-labelledby") or node.text).strip()

    def _close(self, node: _Open) -> None:
        name = " ".join(self._accessible_name(node).split())
        if node.tag == "title" and self.title_text is None:
            self.title_text = name
        elif node.tag == "a" and "href" in node.attrs:
            if not name and not node.attrs.get("title", "").strip():
                self.add(node.line, "error", "link-name", f"link to {node.attrs['href']!r} has no text", "2.4.4")
            elif name.lower().rstrip(".!") in GENERIC_LINK_TEXT:
                self.add(node.line, "warning", "link-text", f"link text {name!r} does not say where it goes", "2.4.4")
        elif node.tag == "button" and not name and not node.attrs.get("title", "").strip():
            self.add(node.line, "error", "button-name", "button has no text or label", "4.1.2")
        elif re.fullmatch(r"h[1-6]", node.tag) and not name:
            self.add(node.line, "error", "empty-heading", f"<{node.tag}> is empty", "1.3.1")

    # -- page-level checks -----------------------------------------------
    def finish(self) -> list[Finding]:
        self.close()
        if self.saw_html and not self.html_lang:
            self.add(1, "error", "html-lang", "<html> has no lang attribute", "3.1.1")
        if not self.title_text:
            self.add(1, "error", "document-title", "page has no <title>", "2.4.2")
        if self.viewport is None:
            self.add(1, "warning", "viewport", "no viewport meta tag; the page will not fit phones")
        else:
            vp = self.viewport.replace(" ", "").lower()
            m = re.search(r"maximum-scale=([\d.]+)", vp)
            if "user-scalable=no" in vp or "user-scalable=0" in vp or (m and float(m.group(1)) < 2):
                self.add(1, "error", "zoom", "viewport blocks zooming", "1.4.4")
        if not self.has_main:
            self.add(1, "warning", "main-landmark", "no <main> landmark", "1.3.1")
        for field_id, line, attrs, named in self.fields:
            if not named and not (field_id and field_id in self.label_for):
                what = attrs.get("name") or attrs.get("type") or "field"
                self.add(line, "error", "form-label", f"form field {what!r} has no label", "1.3.1")
        h1s = [ln for lvl, ln in self.headings if lvl == 1]
        if not h1s:
            self.add(1, "warning", "h1", "page has no <h1>", "1.3.1")
        elif len(h1s) > 1:
            self.add(h1s[1], "warning", "h1", f"page has {len(h1s)} <h1> elements", "1.3.1")
        prev = 0
        for lvl, ln in self.headings:
            if prev and lvl > prev + 1:
                self.add(ln, "warning", "heading-order", f"heading jumps from h{prev} to h{lvl}", "1.3.1")
            prev = lvl
        return sorted(self.findings, key=lambda f: (f.line, f.rule))


def audit_html(text: str, file: str = "<html>") -> list[Finding]:
    auditor = _Auditor(file)
    auditor.feed(text)
    return auditor.finish()


def collect(paths: list[str | Path]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files.extend(sorted(p.rglob("*.html")))
        else:
            files.append(p)
    return files


def audit_paths(paths: list[str | Path]) -> list[Finding]:
    findings: list[Finding] = []
    for f in collect(paths):
        text = f.read_text(encoding="utf-8", errors="replace")
        findings.extend(audit_html(text, f.as_posix()))
    return findings


def report(findings: list[Finding], fmt: str = "text", files: int = 0) -> str:
    if fmt == "json":
        return json.dumps([asdict(f) for f in findings], indent=2, ensure_ascii=False)
    if fmt == "github":
        return "\n".join(f.as_github() for f in findings)
    errors = sum(f.level == "error" for f in findings)
    warnings = len(findings) - errors
    lines = [f.as_text() for f in findings]
    summary = f"{files} page(s) checked: {errors} error(s), {warnings} warning(s)"
    if not findings:
        summary = f"✓ {files} page(s) checked: no problems found"
    lines.append(summary)
    return "\n".join(lines)
