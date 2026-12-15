import json

import pytest

from sitekiln import __version__
from sitekiln.cli import main


def run(capsys, *args):
    code = main(list(args))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert f"sitekiln {__version__}" in capsys.readouterr().out


def test_new_builds_and_audits(tmp_path, capsys):
    code, out, _ = run(capsys, "new", 'a bakery called "Miga"', "-o", str(tmp_path / "s"), "--provider", "offline")
    assert code == 0
    assert "0 accessibility problems" in out
    assert (tmp_path / "s" / "sitekiln.json").exists()
    assert (tmp_path / "s" / "dist" / "index.html").exists()


def test_new_refuses_to_overwrite(tmp_path, capsys):
    run(capsys, "new", "a bakery", "-o", str(tmp_path), "--provider", "offline", "--no-build")
    code, _, err = run(capsys, "new", "a bakery", "-o", str(tmp_path), "--provider", "offline")
    assert code == 2 and "already exists" in err


def test_edit_shows_diff_and_rebuilds(tmp_path, capsys):
    run(capsys, "new", "a bakery", "-o", str(tmp_path), "--provider", "offline")
    code, out, _ = run(capsys, "edit", "make it dark", "--spec", str(tmp_path), "--provider", "offline")
    assert code == 0
    assert '+    "background": "#0f1115"' in out
    assert "applied 2 change(s)" in out
    assert "#0f1115" in (tmp_path / "dist" / "styles.css").read_text(encoding="utf-8")


def test_edit_dry_run_writes_nothing(tmp_path, capsys):
    run(capsys, "new", "a bakery", "-o", str(tmp_path), "--provider", "offline", "--no-build")
    before = (tmp_path / "sitekiln.json").read_text(encoding="utf-8")
    code, out, _ = run(capsys, "edit", "make it dark", "--spec", str(tmp_path), "--provider", "offline", "--dry-run")
    assert code == 0 and "dry run" in out
    assert (tmp_path / "sitekiln.json").read_text(encoding="utf-8") == before


def test_edit_with_patch_file(tmp_path, capsys):
    run(capsys, "new", "a bakery", "-o", str(tmp_path), "--provider", "offline", "--no-build")
    patch = tmp_path / "p.json"
    patch.write_text(json.dumps([{"op": "replace", "path": "/site/name", "value": "Pan"}]), encoding="utf-8")
    code, _, _ = run(capsys, "edit", "--patch", str(patch), "--spec", str(tmp_path / "sitekiln.json"), "--no-build")
    assert code == 0
    assert json.loads((tmp_path / "sitekiln.json").read_text(encoding="utf-8"))["site"]["name"] == "Pan"


def test_patch_file_that_is_not_json_is_a_clean_error(tmp_path, capsys):
    run(capsys, "new", "a bakery", "-o", str(tmp_path), "--provider", "offline", "--no-build")
    patch = tmp_path / "p.json"
    patch.write_text("not json", encoding="utf-8")
    code, _, err = run(capsys, "edit", "--patch", str(patch), "--spec", str(tmp_path), "--no-build")
    assert code == 2 and "is not valid JSON" in err


def test_unknown_offline_edit_is_a_clean_error(tmp_path, capsys):
    run(capsys, "new", "a bakery", "-o", str(tmp_path), "--provider", "offline", "--no-build")
    code, _, err = run(capsys, "edit", "write me a poem", "--spec", str(tmp_path), "--provider", "offline")
    assert code == 2 and "offline drafter" in err


def test_check_and_build(tmp_path, capsys):
    run(capsys, "new", "a bakery", "-o", str(tmp_path), "--provider", "offline", "--no-build")
    assert run(capsys, "check", str(tmp_path))[0] == 0
    code, out, _ = run(capsys, "build", str(tmp_path), "-o", str(tmp_path / "out"))
    assert code == 0 and (tmp_path / "out" / "index.html").exists()
    spec = json.loads((tmp_path / "sitekiln.json").read_text(encoding="utf-8"))
    spec["theme"]["primary"] = "red"
    (tmp_path / "sitekiln.json").write_text(json.dumps(spec), encoding="utf-8")
    code, out, _ = run(capsys, "check", str(tmp_path))
    assert code == 1 and "/theme/primary" in out
    code, _, err = run(capsys, "build", str(tmp_path))
    assert code == 2 and "not valid" in err


def test_audit_exit_codes(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text('<html><body><img src="a.png"></body></html>', encoding="utf-8")
    code, out, _ = run(capsys, "audit", str(page), "--format", "github")
    assert code == 1 and "::error" in out
    page.write_text(
        '<html lang="en"><head><title>x</title></head><body><main><h1>x</h1></main></body></html>', encoding="utf-8"
    )
    assert run(capsys, "audit", str(page))[0] == 0
    assert run(capsys, "audit", str(page), "--strict")[0] == 1
    assert run(capsys, "audit", str(tmp_path / "empty"))[0] == 2


def test_schema(capsys):
    code, out, _ = run(capsys, "schema")
    assert code == 0 and json.loads(out)["title"] == "sitekiln site spec"


def test_missing_spec(tmp_path, capsys):
    code, _, err = run(capsys, "build", str(tmp_path / "nope.json"))
    assert code == 2 and "not found" in err


def test_build_output_on_another_drive(tmp_path, capsys, monkeypatch):
    run(capsys, "new", "a bakery", "-o", str(tmp_path / "s"), "--provider", "offline", "--no-build")

    def other_drive(*_args, **_kwargs):
        raise ValueError("path is on mount 'C:', start on mount 'D:'")

    monkeypatch.setattr("sitekiln.cli.os.path.relpath", other_drive)
    code, out, _ = run(capsys, "build", str(tmp_path / "s"))
    assert code == 0
    assert str(tmp_path / "s" / "dist") in out
