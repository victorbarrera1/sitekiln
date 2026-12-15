import json

from sitekiln.audit import audit_html, audit_paths, report

GOOD = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Ok</title></head>
<body><main><h1>Title</h1><h2>Sub</h2><img src="a.jpg" alt="A red door">
<label for="q">Search</label><input id="q" name="q"><label>Name <input name="n"></label>
<a href="/menu">See the menu</a><a href="/"><img src="logo.svg" alt="Home"></a>
<button aria-label="Close"></button><input type="hidden" name="t"></main></body></html>"""

BAD = """<!doctype html><html><head>
<meta name="viewport" content="width=device-width, maximum-scale=1"></head>
<body><h1>One</h1><h3>Skipped</h3><h1>Two</h1><h2></h2>
<img src="hero.png"><img src="x.jpg" alt="hero.jpg">
<input name="email"><a href="/x"></a><a href="/y">Click here</a><button></button>
<iframe src="https://example.com"></iframe><div tabindex="3" id="d"></div><p id="d"
style="color:#999;background-color:#fff">grey</p></body></html>"""


def rules(findings):
    return {f.rule for f in findings}


def test_good_page_is_clean():
    assert audit_html(GOOD) == []


def test_bad_page_finds_every_problem():
    found = rules(audit_html(BAD, "bad.html"))
    assert found == {
        "html-lang",
        "document-title",
        "zoom",
        "main-landmark",
        "h1",
        "heading-order",
        "empty-heading",
        "img-alt",
        "img-alt-filename",
        "form-label",
        "link-name",
        "link-text",
        "button-name",
        "frame-title",
        "positive-tabindex",
        "duplicate-id",
        "contrast",
    }


def test_line_numbers_and_levels():
    findings = audit_html(BAD, "bad.html")
    img = next(f for f in findings if f.rule == "img-alt")
    assert img.line == 4 and img.level == "error" and img.wcag == "1.1.1"
    assert next(f for f in findings if f.rule == "link-text").level == "warning"


def test_missing_viewport_is_a_warning():
    html = '<html lang="en"><head><title>x</title></head><body><main><h1>x</h1></main></body></html>'
    assert [(f.rule, f.level) for f in audit_html(html)] == [("viewport", "warning")]


def test_formats(tmp_path):
    (tmp_path / "bad.html").write_text(BAD, encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "good.html").write_text(GOOD, encoding="utf-8")
    findings = audit_paths([tmp_path])
    assert all(f.file.endswith("bad.html") for f in findings)
    text = report(findings, "text", 2)
    assert text.splitlines()[-1].startswith("2 page(s) checked:")
    assert json.loads(report(findings, "json"))[0]["file"].endswith("bad.html")
    assert report(findings, "github").startswith("::")
    assert report([], "text", 2) == "✓ 2 page(s) checked: no problems found"
