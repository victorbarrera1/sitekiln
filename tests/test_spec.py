import json
import re
from pathlib import Path

from sitekiln.spec import SECTION_TYPES, SpecError, ensure_valid, to_json_schema, validate


def paths(issues):
    return {i.path for i in issues}


def test_offline_draft_is_valid(spec):
    assert validate(spec) == []


def test_full_spec_is_valid(full_spec):
    assert validate(full_spec) == []


def test_missing_required_fields(spec):
    del spec["site"]["name"]
    del spec["pages"][0]["sections"][0]["heading"]
    assert {"/site/name", "/pages/0/sections/0/heading"} <= paths(validate(spec))


def test_unknown_field_and_bad_colour(spec):
    spec["theme"]["primary"] = "blue"
    spec["site"]["favicon"] = "x.ico"
    found = paths(validate(spec))
    assert "/theme/primary" in found
    assert "/site/favicon" in found


def test_unknown_section_type(spec):
    spec["pages"][0]["sections"].append({"type": "carousel", "heading": "x"})
    issues = validate(spec)
    assert any(i.path.endswith("/type") and "one of" in i.message for i in issues)


def test_generic_link_text_is_rejected(spec):
    spec["pages"][0]["sections"][0]["cta"]["label"] = "Click here"
    assert any("does not say where it goes" in i.message for i in validate(spec))


def test_images_need_real_alt_text(full_spec):
    images = full_spec["pages"][2]["sections"][2]["images"]
    images[0]["alt"] = ""
    images.append({"src": "a.png", "alt": "photo"})
    messages = [i.message for i in validate(full_spec)]
    assert any("needs alt text" in m for m in messages)
    assert any("does not describe" in m for m in messages)


def test_decorative_images_may_have_empty_alt(full_spec):
    assert validate(full_spec) == []


def test_home_page_and_unique_slugs(spec):
    spec["pages"][0]["slug"] = "home"
    spec["pages"][1]["slug"] = "home"
    messages = [i.message for i in validate(spec)]
    assert any("duplicate page slug" in m for m in messages)
    assert any("'index'" in m for m in messages)


def test_internal_links_must_exist(spec):
    spec["pages"][0]["sections"][0]["cta"]["href"] = "menu"
    assert any("does not exist" in i.message for i in validate(spec))


def test_duplicate_section_ids(spec):
    spec["pages"][0]["sections"][0]["id"] = "features"
    assert any("duplicate section id" in i.message for i in validate(spec))


def test_wrong_types(spec):
    spec["version"] = True
    spec["pages"] = "index"
    found = paths(validate(spec))
    assert "/version" in found and "/pages" in found


def test_ensure_valid_raises_with_all_issues(spec):
    spec["theme"]["text"] = "#12"
    spec["site"]["lang"] = "English"
    try:
        ensure_valid(spec)
    except SpecError as exc:
        assert len(exc.issues) == 2
        assert "/theme/text" in str(exc)
    else:
        raise AssertionError("expected SpecError")


def test_json_schema_export():
    schema = to_json_schema()
    sections = schema["properties"]["pages"]["items"]["properties"]["sections"]["items"]
    assert len(sections["oneOf"]) == len(SECTION_TYPES)
    hero = sections["oneOf"][0]
    assert hero["properties"]["type"] == {"const": "hero"}
    assert hero["required"][0] == "type"
    assert "x-tagged" not in str(schema)


def test_readme_example_is_valid():
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
    block = re.search(r"## The spec.*?```json\r?\n(.*?)```", readme, re.S)
    assert block, "the README has no spec example"
    assert validate(json.loads(block.group(1))) == []
