import pytest

from sitekiln.theme import build_palette, contrast, luminance, readable_on


def test_contrast_reference_values():
    assert contrast("#000000", "#ffffff") == pytest.approx(21.0)
    assert contrast("#ffffff", "#ffffff") == pytest.approx(1.0)
    assert contrast("#767676", "#ffffff") == pytest.approx(4.54, abs=0.01)


def test_luminance_bounds():
    assert luminance("#000000") == 0
    assert luminance("#ffffff") == pytest.approx(1.0)


def test_readable_on_keeps_good_colours():
    assert readable_on("#ffffff", "#111111") == "#111111"


def test_readable_on_fixes_low_contrast():
    fixed = readable_on("#ffffff", "#ffd400")
    assert contrast(fixed, "#ffffff") >= 4.5
    fixed_dark = readable_on("#101010", "#303030")
    assert contrast(fixed_dark, "#101010") >= 4.5


@pytest.mark.parametrize(
    "theme",
    [
        {"primary": "#ffd400", "background": "#ffffff", "text": "#bbbbbb"},
        {"primary": "#777777", "background": "#888888", "text": "#999999"},
        {"primary": "#1d4ed8", "background": "#0b0b0b", "text": "#333333"},
        {"primary": "#22c55e", "background": "#fffaf3", "text": "#2b1d12"},
    ],
)
def test_palette_always_passes_aa(theme):
    p = build_palette(theme)
    assert contrast(p.text, p.background) >= 4.5
    assert contrast(p.text, p.surface) >= 4.5
    assert contrast(p.on_primary, p.primary) >= 4.5
    assert contrast(p.link, p.background) >= 4.5
    assert contrast(p.muted, p.surface) >= 4.5
    assert contrast(p.focus, p.background) >= 3.0


def test_palette_explains_what_it_changed():
    p = build_palette({"primary": "#ffd400", "background": "#ffffff", "text": "#cccccc"})
    assert any("text colour" in n for n in p.notes)
    assert any("links use" in n for n in p.notes)


def test_good_palette_has_no_notes():
    assert build_palette({"primary": "#1d4ed8", "background": "#ffffff", "text": "#111827"}).notes == []
