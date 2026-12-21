import pytest

from sitekiln.offline import (
    EditNotUnderstood,
    detect_city,
    detect_kind,
    detect_lang,
    detect_name,
    draft_patch,
    draft_spec,
)
from sitekiln.patch import apply_patch
from sitekiln.spec import validate


@pytest.mark.parametrize(
    "brief,lang",
    [
        ("A bakery for my neighbourhood", "en"),
        ("Una página web para mi panadería en Ñuñoa", "es"),
    ],
)
def test_detect_lang(brief, lang):
    assert detect_lang(brief) == lang


@pytest.mark.parametrize(
    "brief,kind",
    [
        ("coffee and pastries", "cafe"),
        ("clínica dental", "health"),
        ("CrossFit box", "gym"),
        ("a SaaS for invoices", "software"),
        ("photography portfolio", "portfolio"),
        ("something else entirely", "generic"),
    ],
)
def test_detect_kind(brief, kind):
    assert detect_kind(brief) == kind


def test_detect_name_and_city():
    assert detect_name('a gym called "Cumbre Fitness"') == "Cumbre Fitness"
    assert detect_name("a dentist named Sonrisa Clara in Talca") == "Sonrisa Clara"
    assert detect_name("una farmacia llamada Farmacia Aurora") == "Farmacia Aurora"
    assert detect_name("a bakery") is None
    assert detect_city("a bakery in San Francisco") == "San Francisco"
    assert detect_city("una botillería en Viña del Mar") == "Viña del Mar"


def test_draft_never_invents_contact_details():
    spec = draft_spec("a bakery")
    contact = spec["pages"][1]["sections"][0]
    assert contact["email"].endswith("@example.com")
    assert "phone" not in contact and "address" not in contact
    assert not any(s["type"] == "testimonials" for p in spec["pages"] for s in p["sections"])


@pytest.mark.parametrize(
    "instruction,check",
    [
        ("make it dark", lambda s: s["theme"]["background"] == "#0f1115"),
        ("hazlo oscuro", lambda s: s["theme"]["text"] == "#f5f5f4"),
        ("make it light", lambda s: s["theme"]["background"] == "#ffffff"),
        ("change the primary colour to #0f766e", lambda s: s["theme"]["primary"] == "#0f766e"),
        ("cambia el color principal a verde", lambda s: s["theme"]["primary"] == "#16a34a"),
        ('rename the site to "Miga Café"', lambda s: s["site"]["name"] == "Miga Café"),
        (
            "change the headline to Bread worth waking up for",
            lambda s: s["pages"][0]["sections"][0]["heading"] == "Bread worth waking up for",
        ),
        ("use a mono font", lambda s: s["theme"]["font"] == "mono"),
        ("remove the faq section", lambda s: all(x["type"] != "faq" for x in s["pages"][0]["sections"])),
        ("quita la sección de preguntas", lambda s: all(x["type"] != "faq" for x in s["pages"][0]["sections"])),
        ("add a pricing section", lambda s: s["pages"][0]["sections"][-1]["type"] == "pricing"),
        ("agrega una sección de contacto", lambda s: s["pages"][0]["sections"][-1]["type"] == "contact"),
    ],
)
def test_offline_edits(spec, instruction, check):
    out = apply_patch(spec, draft_patch(spec, instruction))
    assert check(out)
    assert validate(out) == []


def test_unknown_edit(spec):
    with pytest.raises(EditNotUnderstood):
        draft_patch(spec, "write a blog post about sourdough")
