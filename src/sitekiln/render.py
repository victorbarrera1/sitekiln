"""Deterministic renderer: site spec in, static accessible HTML out.

No JavaScript, no external requests, one small stylesheet. Every piece of
markup comes from this file, so accessibility is fixed in one place instead of
being re-generated (and re-broken) by a model on every run.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sitekiln import __version__
from sitekiln.i18n import strings
from sitekiln.spec import ensure_valid
from sitekiln.theme import FONTS, Palette, build_palette


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def page_file(slug: str) -> str:
    return "index.html" if slug == "index" else f"{slug}.html"


def resolve_href(href: str) -> str:
    """Turn spec links like ``about`` or ``about#team`` into file links."""
    if re.match(r"^[a-z0-9][a-z0-9-]*(\.html)?(#|$)", href):
        slug, _, anchor = href.partition("#")
        target = page_file(slug.removesuffix(".html"))
        return f"{target}#{anchor}" if anchor else target
    return href


@dataclass
class Ctx:
    spec: dict[str, Any]
    palette: Palette
    t: dict[str, str]
    heading_used: bool = False
    ids: set[str] = field(default_factory=set)

    def section_id(self, section: dict[str, Any]) -> str:
        base = section.get("id") or section["type"]
        candidate, n = base, 2
        while candidate in self.ids:
            candidate, n = f"{base}-{n}", n + 1
        self.ids.add(candidate)
        return candidate


def _link(link: dict[str, str], cls: str = "") -> str:
    klass = f' class="{cls}"' if cls else ""
    return f'<a{klass} href="{esc(resolve_href(link["href"]))}">{esc(link["label"])}</a>'


def _img(image: dict[str, Any]) -> str:
    alt = "" if image.get("decorative") else image.get("alt", "")
    return f'<img src="{esc(image["src"])}" alt="{esc(alt)}" loading="lazy" decoding="async">'


def _h(ctx: Ctx, text: str, sid: str) -> str:
    """The section's own heading: h1 for the first one on the page, h2 after."""
    if not ctx.heading_used:
        ctx.heading_used = True
        return f'<h1 id="{sid}-title">{esc(text)}</h1>'
    return f'<h2 id="{sid}-title">{esc(text)}</h2>'


def _open(sid: str, kind: str) -> str:
    return f'<section id="{sid}" class="s s-{kind}" aria-labelledby="{sid}-title"><div class="wrap">'


_CLOSE = "</div></section>"


def r_hero(s: dict, ctx: Ctx, sid: str) -> str:
    parts = [_open(sid, "hero"), '<div class="hero-text">', _h(ctx, s["heading"], sid)]
    if s.get("subheading"):
        parts.append(f'<p class="lead">{esc(s["subheading"])}</p>')
    buttons = []
    if s.get("cta"):
        buttons.append(_link(s["cta"], "btn"))
    if s.get("secondary_cta"):
        buttons.append(_link(s["secondary_cta"], "btn btn-ghost"))
    if buttons:
        parts.append(f'<p class="actions">{"".join(buttons)}</p>')
    parts.append("</div>")
    if s.get("image"):
        parts.append(f'<div class="hero-media">{_img(s["image"])}</div>')
    parts.append(_CLOSE)
    return "".join(parts)


def r_features(s: dict, ctx: Ctx, sid: str) -> str:
    parts = [_open(sid, "features"), _h(ctx, s["heading"], sid)]
    if s.get("intro"):
        parts.append(f'<p class="lead">{esc(s["intro"])}</p>')
    parts.append('<ul class="grid" role="list">')
    for item in s["items"]:
        parts.append(f'<li class="card"><h3>{esc(item["title"])}</h3><p>{esc(item["text"])}</p></li>')
    parts.append("</ul>" + _CLOSE)
    return "".join(parts)


def r_text(s: dict, ctx: Ctx, sid: str) -> str:
    body = "".join(f"<p>{esc(p)}</p>" for p in s["paragraphs"])
    return f'{_open(sid, "text")}{_h(ctx, s["heading"], sid)}<div class="prose">{body}</div>{_CLOSE}'


def r_pricing(s: dict, ctx: Ctx, sid: str) -> str:
    parts = [_open(sid, "pricing"), _h(ctx, s["heading"], sid)]
    if s.get("intro"):
        parts.append(f'<p class="lead">{esc(s["intro"])}</p>')
    parts.append('<ul class="grid plans" role="list">')
    for plan in s["plans"]:
        cls = "card plan plan-highlight" if plan.get("highlight") else "card plan"
        badge = f'<p class="badge">{esc(ctx.t["popular"])}</p>' if plan.get("highlight") else ""
        period = f' <span class="period">{esc(plan["period"])}</span>' if plan.get("period") else ""
        feats = "".join(f"<li>{esc(f)}</li>" for f in plan["features"])
        cta = f"<p>{_link(plan['cta'], 'btn')}</p>" if plan.get("cta") else ""
        parts.append(
            f'<li class="{cls}">{badge}<h3>{esc(plan["name"])}</h3>'
            f'<p class="price">{esc(plan["price"])}{period}</p><ul class="checks">{feats}</ul>{cta}</li>'
        )
    parts.append("</ul>" + _CLOSE)
    return "".join(parts)


def r_faq(s: dict, ctx: Ctx, sid: str) -> str:
    items = "".join(
        f"<details><summary>{esc(i['question'])}</summary><p>{esc(i['answer'])}</p></details>" for i in s["items"]
    )
    return f'{_open(sid, "faq")}{_h(ctx, s["heading"], sid)}<div class="faq">{items}</div>{_CLOSE}'


def r_testimonials(s: dict, ctx: Ctx, sid: str) -> str:
    parts = [_open(sid, "testimonials"), _h(ctx, s["heading"], sid), '<ul class="grid" role="list">']
    for item in s["items"]:
        role = f', <span class="role">{esc(item["role"])}</span>' if item.get("role") else ""
        parts.append(
            f'<li class="card"><figure><blockquote><p>{esc(item["quote"])}</p></blockquote>'
            f"<figcaption>{esc(item['author'])}{role}</figcaption></figure></li>"
        )
    parts.append("</ul>" + _CLOSE)
    return "".join(parts)


def r_gallery(s: dict, ctx: Ctx, sid: str) -> str:
    imgs = "".join(f"<li>{_img(i)}</li>" for i in s["images"])
    return f'{_open(sid, "gallery")}{_h(ctx, s["heading"], sid)}<ul class="gallery" role="list">{imgs}</ul>{_CLOSE}'


def r_contact(s: dict, ctx: Ctx, sid: str) -> str:
    t = ctx.t
    parts = [_open(sid, "contact"), _h(ctx, s["heading"], sid)]
    if s.get("text"):
        parts.append(f'<p class="lead">{esc(s["text"])}</p>')
    details = []
    if s.get("email"):
        details.append(f'<dt>{esc(t["email"])}</dt><dd><a href="mailto:{esc(s["email"])}">{esc(s["email"])}</a></dd>')
    if s.get("phone"):
        tel = re.sub(r"[^+\d]", "", s["phone"])
        details.append(f'<dt>{esc(t["phone"])}</dt><dd><a href="tel:{esc(tel)}">{esc(s["phone"])}</a></dd>')
    if s.get("address"):
        details.append(f"<dt>{esc(t['address'])}</dt><dd>{esc(s['address'])}</dd>")
    if s.get("hours"):
        hours = "<br>".join(esc(h) for h in s["hours"])
        details.append(f"<dt>{esc(t['hours'])}</dt><dd>{hours}</dd>")
    cols = []
    if details:
        cols.append(f'<dl class="details">{"".join(details)}</dl>')
    if s.get("form_action"):
        action = s["form_action"]
        enctype = ' enctype="text/plain"' if action.startswith("mailto:") else ""
        req = f'<span class="req"> ({esc(t["required"])})</span>'
        cols.append(
            f'<form class="form" action="{esc(resolve_href(action))}" method="post"{enctype}>'
            f'<p><label for="{sid}-name">{esc(t["name"])}{req}</label>'
            f'<input id="{sid}-name" name="name" autocomplete="name" required></p>'
            f'<p><label for="{sid}-email">{esc(t["email"])}{req}</label>'
            f'<input id="{sid}-email" name="email" type="email" autocomplete="email" required></p>'
            f'<p><label for="{sid}-message">{esc(t["message"])}{req}</label>'
            f'<textarea id="{sid}-message" name="message" rows="5" required></textarea></p>'
            f'<p><button class="btn" type="submit">{esc(t["send"])}</button></p></form>'
        )
    if cols:
        parts.append(f'<div class="cols">{"".join(cols)}</div>')
    parts.append(_CLOSE)
    return "".join(parts)


def r_cta(s: dict, ctx: Ctx, sid: str) -> str:
    text = f'<p class="lead">{esc(s["text"])}</p>' if s.get("text") else ""
    return (
        f'{_open(sid, "cta")}<div class="cta-box">{_h(ctx, s["heading"], sid)}{text}'
        f'<p class="actions">{_link(s["button"], "btn")}</p></div>{_CLOSE}'
    )


RENDERERS: dict[str, Callable[[dict, Ctx, str], str]] = {
    "hero": r_hero,
    "features": r_features,
    "text": r_text,
    "pricing": r_pricing,
    "faq": r_faq,
    "testimonials": r_testimonials,
    "gallery": r_gallery,
    "contact": r_contact,
    "cta": r_cta,
}


def stylesheet(theme: dict[str, Any], p: Palette) -> str:
    radius = theme.get("radius", 10)
    font = FONTS[theme.get("font", "sans")]
    return f"""/* generated by sitekiln {__version__} */
:root{{--bg:{p.background};--text:{p.text};--muted:{p.muted};--primary:{p.primary};--on-primary:{p.on_primary};--link:{p.link};--surface:{p.surface};--border:{p.border};--focus:{p.focus};--radius:{radius}px;--font:{font}}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--bg);color:var(--text);font-family:var(--font);font-size:1.0625rem;line-height:1.6}}
img{{max-width:100%;height:auto;display:block;border-radius:var(--radius)}}
a{{color:var(--link);text-underline-offset:.15em}}
a:hover{{text-decoration-thickness:2px}}
:focus-visible{{outline:3px solid var(--focus);outline-offset:3px}}
h1,h2,h3{{line-height:1.2;margin:0 0 .6em}}
h1{{font-size:clamp(2rem,5vw,3.25rem)}}
h2{{font-size:clamp(1.5rem,3.5vw,2.25rem)}}
h3{{font-size:1.2rem}}
p{{margin:0 0 1em}}
.wrap{{max-width:68rem;margin:0 auto;padding:0 1.25rem}}
.skip{{position:absolute;left:-999px;top:.5rem;background:var(--primary);color:var(--on-primary);padding:.6rem 1rem;border-radius:var(--radius);z-index:10}}
.skip:focus{{left:.5rem}}
.site-header{{border-bottom:1px solid var(--border)}}
.site-header .wrap{{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.75rem;padding-top:1rem;padding-bottom:1rem}}
.brand{{font-weight:700;font-size:1.15rem;color:var(--text);text-decoration:none}}
.site-nav ul{{list-style:none;display:flex;flex-wrap:wrap;gap:1.25rem;margin:0;padding:0}}
.site-nav a{{color:var(--text);text-decoration:none;padding:.25rem 0}}
.site-nav a[aria-current="page"]{{text-decoration:underline;text-decoration-thickness:2px}}
.page-title{{padding-top:3rem}}
.s{{padding:3.5rem 0}}
.s:nth-of-type(even){{background:var(--surface)}}
.lead{{font-size:1.2rem;color:var(--muted);max-width:42rem}}
.s-hero{{padding:5rem 0 4rem}}
.s-hero .wrap{{display:grid;gap:2.5rem;align-items:center}}
@media (min-width:52rem){{.s-hero .wrap:has(.hero-media){{grid-template-columns:1.1fr .9fr}}}}
.actions{{display:flex;flex-wrap:wrap;gap:.75rem;margin-top:1.5rem}}
.btn{{display:inline-block;background:var(--primary);color:var(--on-primary);padding:.8rem 1.4rem;border-radius:var(--radius);text-decoration:none;font-weight:600;border:2px solid var(--primary);font:inherit;font-weight:600;cursor:pointer;min-height:44px}}
.btn-ghost{{background:transparent;color:var(--link);border-color:currentColor}}
.grid{{list-style:none;margin:1.5rem 0 0;padding:0;display:grid;gap:1.25rem;grid-template-columns:repeat(auto-fit,minmax(15rem,1fr))}}
.card{{background:var(--bg);border:1px solid var(--border);border-radius:var(--radius);padding:1.5rem}}
.card p:last-child{{margin-bottom:0}}
.plan-highlight{{border:2px solid var(--primary)}}
.badge{{display:inline-block;background:var(--primary);color:var(--on-primary);font-size:.85rem;font-weight:600;padding:.15rem .6rem;border-radius:999px}}
.price{{font-size:2rem;font-weight:700;margin:.25rem 0 1rem}}
.period{{font-size:1rem;font-weight:400;color:var(--muted)}}
.checks{{padding-left:1.2rem;margin:0 0 1.25rem}}
.prose{{max-width:44rem}}
.faq{{max-width:48rem}}
details{{border-bottom:1px solid var(--border);padding:1rem 0}}
summary{{cursor:pointer;font-weight:600}}
details p{{margin:.75rem 0 0}}
blockquote{{margin:0 0 1rem;font-size:1.1rem}}
figure{{margin:0}}
figcaption{{font-weight:600}}
.role{{font-weight:400;color:var(--muted)}}
.gallery{{list-style:none;margin:1.5rem 0 0;padding:0;display:grid;gap:1rem;grid-template-columns:repeat(auto-fill,minmax(14rem,1fr))}}
.cols{{display:grid;gap:2rem;margin-top:1.5rem}}
@media (min-width:52rem){{.cols{{grid-template-columns:1fr 1fr}}}}
.details dt{{font-weight:600}}
.details dd{{margin:0 0 1rem}}
.form label{{display:block;font-weight:600;margin-bottom:.3rem}}
.req{{font-weight:400;color:var(--muted)}}
.form input,.form textarea{{width:100%;font:inherit;color:var(--text);background:var(--bg);border:2px solid var(--border);border-radius:var(--radius);padding:.65rem .8rem;min-height:44px}}
.cta-box{{text-align:center;max-width:44rem;margin:0 auto}}
.cta-box .lead{{margin:0 auto}}
.cta-box .actions{{justify-content:center}}
.site-footer{{border-top:1px solid var(--border);padding:2rem 0;color:var(--muted)}}
.site-footer p{{margin:0}}
@media (prefers-reduced-motion:reduce){{*{{scroll-behavior:auto!important;transition:none!important;animation:none!important}}}}
"""


def render_page(spec: dict[str, Any], page: dict[str, Any], palette: Palette) -> str:
    site = spec["site"]
    lang = site["lang"]
    t = strings(lang)
    ctx = Ctx(spec=spec, palette=palette, t=t)

    nav_items = []
    for other in spec["pages"]:
        label = other.get("nav_label") or (t["home"] if other["slug"] == "index" else other["title"])
        current = ' aria-current="page"' if other["slug"] == page["slug"] else ""
        nav_items.append(f'<li><a href="{page_file(other["slug"])}"{current}>{esc(label)}</a></li>')
    nav = ""
    if len(spec["pages"]) > 1:
        nav = f'<nav class="site-nav" aria-label="{esc(t["nav"])}"><ul>{"".join(nav_items)}</ul></nav>'

    body = []
    first = page["sections"][0]["type"] if page["sections"] else None
    if first != "hero":
        ctx.heading_used = True
        body.append(f'<div class="wrap page-title"><h1>{esc(page["title"])}</h1></div>')
    for section in page["sections"]:
        sid = ctx.section_id(section)
        body.append(RENDERERS[section["type"]](section, ctx, sid))

    is_home = page["slug"] == "index"
    title = site["name"] if is_home and page["title"] == site["name"] else f"{page['title']} · {site['name']}"
    description = page.get("description") or site["description"]
    canonical = ""
    if site.get("url"):
        url = site["url"].rstrip("/") + "/" + ("" if is_home else page_file(page["slug"]))
        canonical = f'<link rel="canonical" href="{esc(url)}"><meta property="og:url" content="{esc(url)}">'
    footer = site.get("footer") or f"© {site['name']}"

    return (
        "<!doctype html>\n"
        f'<html lang="{esc(lang)}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(title)}</title>\n"
        f'<meta name="description" content="{esc(description)}">\n'
        f'<meta name="generator" content="sitekiln {__version__}">\n'
        f'<meta name="theme-color" content="{esc(palette.primary)}">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(description)}">\n'
        f'<meta property="og:type" content="website">\n{canonical}\n'
        '<link rel="stylesheet" href="styles.css">\n</head>\n<body>\n'
        f'<a class="skip" href="#main">{esc(t["skip"])}</a>\n'
        f'<header class="site-header"><div class="wrap"><a class="brand" href="index.html">{esc(site["name"])}</a>{nav}</div></header>\n'
        f'<main id="main" tabindex="-1">\n{chr(10).join(body)}\n</main>\n'
        f'<footer class="site-footer"><div class="wrap"><p>{esc(footer)}</p></div></footer>\n'
        "</body>\n</html>\n"
    )


def llms_txt(spec: dict[str, Any]) -> str:
    site = spec["site"]
    lines = [f"# {site['name']}", "", f"> {site['description']}", "", "## Pages", ""]
    base = site.get("url", "").rstrip("/")
    for page in spec["pages"]:
        href = f"{base}/{page_file(page['slug'])}" if base else page_file(page["slug"])
        desc = page.get("description")
        lines.append(f"- [{page['title']}]({href})" + (f": {desc}" if desc else ""))
    return "\n".join(lines) + "\n"


def sitemap(spec: dict[str, Any]) -> str | None:
    base = spec["site"].get("url")
    if not base:
        return None
    base = base.rstrip("/")
    urls = "".join(
        f"<url><loc>{esc(base + '/' + ('' if p['slug'] == 'index' else page_file(p['slug'])))}</loc></url>"
        for p in spec["pages"]
    )
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'


@dataclass
class BuildResult:
    out_dir: Path
    files: list[Path]
    notes: list[str]

    @property
    def size(self) -> int:
        return sum(f.stat().st_size for f in self.files)


def build(spec: dict[str, Any], out_dir: str | Path) -> BuildResult:
    """Render ``spec`` into ``out_dir`` and return what was written."""
    ensure_valid(spec)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    palette = build_palette(spec["theme"])
    files: list[Path] = []

    def write(name: str, text: str) -> None:
        path = out / name
        path.write_text(text, encoding="utf-8", newline="\n")
        files.append(path)

    write("styles.css", stylesheet(spec["theme"], palette))
    for page in spec["pages"]:
        write(page_file(page["slug"]), render_page(spec, page, palette))
    write("llms.txt", llms_txt(spec))
    sm = sitemap(spec)
    if sm:
        write("sitemap.xml", sm)
        write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {spec['site']['url'].rstrip('/')}/sitemap.xml\n")
    return BuildResult(out_dir=out, files=files, notes=list(palette.notes))
