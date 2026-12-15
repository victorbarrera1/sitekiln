"""Command line interface."""

from __future__ import annotations

import argparse
import difflib
import functools
import http.server
import json
import os
import sys
from pathlib import Path

from sitekiln import __version__
from sitekiln.audit import audit_paths, collect, report
from sitekiln.generate import generate_patch, generate_spec
from sitekiln.offline import EditNotUnderstood
from sitekiln.patch import PatchError, apply_patch
from sitekiln.providers import ProviderError, make_provider
from sitekiln.render import build
from sitekiln.spec import SpecError, dump, load, save, to_json_schema, validate

SPEC_FILE = "sitekiln.json"


class Style:
    def __init__(self, enabled: bool):
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def green(self, t: str) -> str:
        return self._wrap("32", t)

    def red(self, t: str) -> str:
        return self._wrap("31", t)

    def yellow(self, t: str) -> str:
        return self._wrap("33", t)

    def dim(self, t: str) -> str:
        return self._wrap("2", t)

    def bold(self, t: str) -> str:
        return self._wrap("1", t)


def _style() -> Style:
    return Style(sys.stdout.isatty() and "NO_COLOR" not in os.environ)


def _spec_path(arg: str | None) -> Path:
    path = Path(arg or ".")
    return path / SPEC_FILE if path.is_dir() else path


def _provider(args: argparse.Namespace):
    return make_provider(args.provider, args.model, args.base_url, timeout=args.timeout)


def _add_model_args(p: argparse.ArgumentParser) -> None:
    g = p.add_argument_group("model")
    g.add_argument(
        "--provider",
        choices=["auto", "offline", "ollama", "openai"],
        help="where the text comes from (default: $SITEKILN_PROVIDER or auto)",
    )
    g.add_argument("--model", help="model name, e.g. llama3.1:8b or qwen2.5:7b (default: $SITEKILN_MODEL)")
    g.add_argument("--base-url", help="Ollama host or OpenAI-compatible base URL")
    g.add_argument("--timeout", type=float, help="seconds to wait for the model (default 300)")
    g.add_argument("--retries", type=int, default=2, help="times to send validation errors back to the model")


def _display_path(path: Path) -> str:
    """Path relative to the working folder, or absolute when that is impossible (another drive on Windows)."""
    try:
        return os.path.relpath(path)
    except ValueError:
        return str(path)


def _print_build(result, s: Style, spec_path: Path | None = None) -> None:
    for note in result.notes:
        print(s.yellow("! ") + note)
    rel = _display_path(result.out_dir)
    pages = sum(1 for f in result.files if f.suffix == ".html")
    print(s.green("✓ ") + f"built {pages} page(s) into {rel}/ ({result.size / 1024:.1f} KB, no JavaScript)")


def _print_audit(out_dir: Path, s: Style) -> int:
    findings = audit_paths([out_dir])
    errors = [f for f in findings if f.level == "error"]
    pages = len(collect([out_dir]))
    if not findings:
        print(s.green("✓ ") + f"audit: {pages} page(s), 0 accessibility problems")
    else:
        print(report(findings, "text", pages))
    return 1 if errors else 0


def cmd_new(args: argparse.Namespace) -> int:
    s = _style()
    out = Path(args.output)
    spec_path = out / SPEC_FILE
    if spec_path.exists() and not args.force:
        print(s.red("✗ ") + f"{spec_path} already exists (use --force to replace it)", file=sys.stderr)
        return 2
    provider = _provider(args)
    print(s.dim(f"drafting with {provider.describe()}..."))
    outcome = generate_spec(provider, args.brief, args.lang, args.retries, log=lambda m: print(s.dim("  " + m)))
    spec = outcome.value
    out.mkdir(parents=True, exist_ok=True)
    save(spec, spec_path)
    sections = sum(len(p["sections"]) for p in spec["pages"])
    tries = f" after {outcome.attempts} attempt(s)" if outcome.attempts > 1 else ""
    print(s.green("✓ ") + f"wrote {spec_path} ({len(spec['pages'])} page(s), {sections} sections{tries})")
    for issue in outcome.issues:
        print(s.yellow("! ") + str(issue))
    if args.no_build:
        return 0
    result = build(spec, out / "dist")
    _print_build(result, s)
    return _print_audit(out / "dist", s)


def cmd_build(args: argparse.Namespace) -> int:
    s = _style()
    spec_path = _spec_path(args.spec)
    spec = load(spec_path)
    out = Path(args.output) if args.output else spec_path.parent / "dist"
    result = build(spec, out)
    _print_build(result, s)
    if args.no_audit:
        return 0
    return _print_audit(out, s)


def _diff(before: dict, after: dict, s: Style, name: str) -> str:
    lines = difflib.unified_diff(
        dump(before).splitlines(), dump(after).splitlines(), f"a/{name}", f"b/{name}", lineterm="", n=1
    )
    out = []
    for line in lines:
        if line.startswith("+") and not line.startswith("+++"):
            out.append(s.green(line))
        elif line.startswith("-") and not line.startswith("---"):
            out.append(s.red(line))
        elif line.startswith("@@"):
            out.append(s.dim(line))
        else:
            out.append(line)
    return "\n".join(out)


def cmd_edit(args: argparse.Namespace) -> int:
    s = _style()
    spec_path = _spec_path(args.spec)
    spec = load(spec_path)
    if args.patch:
        try:
            ops = json.loads(Path(args.patch).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise PatchError(
                f"{args.patch} is not valid JSON (line {exc.lineno}, column {exc.colno}): {exc.msg}"
            ) from exc
        if isinstance(ops, dict):
            ops = ops.get("patch", ops)
        after = apply_patch(spec, ops)
        problems = [i for i in validate(after) if i.level == "error"]
        if problems:
            raise SpecError(problems)
    else:
        provider = _provider(args)
        outcome = generate_patch(provider, spec, args.instruction, args.retries, log=lambda m: print(s.dim("  " + m)))
        ops = outcome.value
        after = apply_patch(spec, ops)
    print(_diff(spec, after, s, spec_path.name) or s.dim("(no change)"))
    if args.dry_run:
        print(s.dim("dry run: nothing written"))
        return 0
    save(after, spec_path)
    print(s.green("✓ ") + f"applied {len(ops)} change(s) to {spec_path}")
    if args.no_build:
        return 0
    result = build(after, spec_path.parent / "dist")
    _print_build(result, s)
    return _print_audit(spec_path.parent / "dist", s)


def cmd_audit(args: argparse.Namespace) -> int:
    files = collect(args.paths)
    if not files:
        print("no HTML files found", file=sys.stderr)
        return 2
    findings = audit_paths(args.paths)
    print(report(findings, args.format, len(files)))
    errors = sum(f.level == "error" for f in findings)
    warnings = len(findings) - errors
    return 1 if errors or (args.strict and warnings) else 0


def cmd_check(args: argparse.Namespace) -> int:
    s = _style()
    spec_path = _spec_path(args.spec)
    issues = validate(load(spec_path))
    for issue in issues:
        print((s.red("✗ ") if issue.level == "error" else s.yellow("! ")) + str(issue))
    if not issues:
        print(s.green("✓ ") + f"{spec_path} is a valid site spec")
    return 1 if any(i.level == "error" for i in issues) else 0


def cmd_schema(args: argparse.Namespace) -> int:
    print(json.dumps(to_json_schema(), indent=2, ensure_ascii=False))
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    root = Path(args.dir)
    if (root / SPEC_FILE).exists() and (root / "dist").is_dir():
        root = root / "dist"
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    with http.server.ThreadingHTTPServer((args.host, args.port), handler) as server:
        print(f"serving {root} at http://{args.host}:{args.port}/ (Ctrl+C to stop)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sitekiln",
        description="Describe a site in plain words; a local model writes the content, sitekiln writes accessible HTML.",
    )
    parser.add_argument("--version", action="version", version=f"sitekiln {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    p = sub.add_parser("new", help="draft a site spec from a brief and build it")
    p.add_argument("brief", help='what the site is about, e.g. "a bakery called Miga in Valparaíso"')
    p.add_argument("-o", "--output", default="site", help="project folder (default: site)")
    p.add_argument("--lang", help="language code for the site, e.g. en, es (default: language of the brief)")
    p.add_argument("--no-build", action="store_true", help="only write sitekiln.json")
    p.add_argument("--force", action="store_true", help="replace an existing spec")
    _add_model_args(p)
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("build", help="render a spec into static HTML")
    p.add_argument("spec", nargs="?", help="spec file or project folder (default: .)")
    p.add_argument("-o", "--output", help="output folder (default: dist next to the spec)")
    p.add_argument("--no-audit", action="store_true", help="skip the accessibility audit")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("edit", help="change the site in plain words; shows the diff of the spec")
    p.add_argument("instruction", nargs="?", default="", help='e.g. "make it dark" or "add a FAQ section"')
    p.add_argument("--spec", help="spec file or project folder (default: .)")
    p.add_argument("--patch", help="apply a JSON Patch file instead of asking a model")
    p.add_argument("--dry-run", action="store_true", help="show the diff without writing")
    p.add_argument("--no-build", action="store_true", help="do not rebuild after editing")
    _add_model_args(p)
    p.set_defaults(func=cmd_edit)

    p = sub.add_parser("audit", help="check any HTML files or folders for common accessibility failures")
    p.add_argument("paths", nargs="+", help="HTML files or folders")
    p.add_argument("--format", choices=["text", "json", "github"], default="text")
    p.add_argument("--strict", action="store_true", help="fail on warnings too")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("check", help="validate a spec without building")
    p.add_argument("spec", nargs="?", help="spec file or project folder (default: .)")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("schema", help="print the spec's JSON Schema")
    p.set_defaults(func=cmd_schema)

    p = sub.add_parser("serve", help="preview a built site locally")
    p.add_argument("dir", nargs="?", default=".", help="project or dist folder (default: .)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "edit" and not args.instruction and not args.patch:
        parser.error("edit needs an instruction or --patch")
    try:
        return args.func(args)
    except (SpecError, PatchError, ProviderError, EditNotUnderstood) as exc:
        print(f"sitekiln: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"sitekiln: file not found: {exc.filename}", file=sys.stderr)
        return 2
