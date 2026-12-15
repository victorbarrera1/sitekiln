import re

import pytest

from sitekiln.audit import audit_paths
from sitekiln.offline import KINDS, draft_spec
from sitekiln.render import build, resolve_href
from sitekiln.spec import SpecError


def read(path):
    return path.read_text(encoding="utf-8")


def test_build_writes_pages_and_assets(tmp_path, full_spec):
    result = build(full_spec, tmp_path)
    names = sorted(p.name for p in result.files)
    assert names == ["about.html", "contact.html", "index.html", "llms.txt", "robots.txt", "sitemap.xml", "styles.css"]
    assert result.size > 0


def test_page_structure(tmp_path, full_spec):
    build(full_spec, tmp_path)
    html = read(tmp_path / "index.html")
    assert '<html lang="en">' in html
    assert '<a class="skip" href="#main">' in html
    assert '<main id="main"' in html
    assert html.count("<h1") == 1
    assert '<a href="index.html" aria-current="page">' in html
    assert "<script" not in html


def test_page_without_hero_gets_title_h1(tmp_path, full_spec):
    build(full_spec, tmp_path)
    html = read(tmp_path / "about.html")
    assert html.count("<h1") == 1
    assert "<h1>About us</h1>" in html
    levels = [int(n) for n in re.findall(r"<h([1-6])", html)]
    assert all(b <= a + 1 for a, b in zip(levels, levels[1:], strict=False))


def test_content_is_escaped(tmp_path, full_spec):
    full_spec["site"]["name"] = 'Miga <script>alert("x")</script>'
    build(full_spec, tmp_path)
    html = read(tmp_path / "index.html")
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;daily&gt; &amp; early" in read(tmp_path / "about.html")


def test_links_and_images(tmp_path, full_spec):
    build(full_spec, tmp_path)
    about = read(tmp_path / "about.html")
    assert 'href="contact.html#contact"' in about
    assert 'alt="The wooden counter with fresh loaves"' in about
    assert '<img src="img/pattern.svg" alt=""' in about
    assert "Most popular" in about


def test_resolve_href():
    assert resolve_href("index") == "index.html"
    assert resolve_href("about#team") == "about.html#team"
    assert resolve_href("#faq") == "#faq"
    assert resolve_href("https://example.com") == "https://example.com"
    assert resolve_href("mailto:a@b.co") == "mailto:a@b.co"


def test_seo_files(tmp_path, full_spec):
    build(full_spec, tmp_path)
    assert "<loc>https://miga.example.com/about.html</loc>" in read(tmp_path / "sitemap.xml")
    assert 'rel="canonical" href="https://miga.example.com/"' in read(tmp_path / "index.html")
    assert "- [About us](https://miga.example.com/about.html): Who we are." in read(tmp_path / "llms.txt")


def test_build_is_deterministic(tmp_path, full_spec):
    build(full_spec, tmp_path / "a")
    build(full_spec, tmp_path / "b")
    for name in ("index.html", "about.html", "styles.css"):
        assert read(tmp_path / "a" / name) == read(tmp_path / "b" / name)


def test_contact_form_is_labelled(tmp_path, spec):
    spec["pages"][1]["sections"][0]["form_action"] = "https://formspree.io/f/abc"
    spec["pages"][1]["sections"][0]["phone"] = "+56 9 1234 5678"
    build(spec, tmp_path)
    html = read(tmp_path / "contact.html")
    for field in ("name", "email", "message"):
        assert f'<label for="contact-{field}">' in html
    assert 'href="tel:+56912345678"' in html


def test_low_contrast_theme_is_fixed(tmp_path, spec):
    spec["theme"].update({"primary": "#ffd400", "background": "#ffffff", "text": "#cccccc"})
    result = build(spec, tmp_path)
    assert result.notes
    assert "--text:#cccccc" not in read(tmp_path / "styles.css")


def test_invalid_spec_is_not_built(tmp_path, spec):
    del spec["pages"]
    with pytest.raises(SpecError):
        build(spec, tmp_path)
    assert not (tmp_path / "index.html").exists()


@pytest.mark.parametrize("kind", sorted(KINDS))
@pytest.mark.parametrize("lang", ["en", "es"])
def test_every_offline_draft_passes_the_audit(tmp_path, kind, lang):
    words = {
        "cafe": "coffee",
        "restaurant": "restaurant",
        "gym": "gym",
        "health": "dentist",
        "software": "saas",
        "portfolio": "portfolio",
        "generic": "shop",
    }
    spec = draft_spec(f'a {words[kind]} called "Test" in Santiago', lang)
    build(spec, tmp_path)
    assert audit_paths([tmp_path]) == []


def test_spanish_site(tmp_path):
    spec = draft_spec('Un gimnasio llamado "Apex" en Antofagasta')
    build(spec, tmp_path)
    html = read(tmp_path / "index.html")
    assert '<html lang="es">' in html
    assert "Saltar al contenido" in html
    assert "El más elegido" in html
