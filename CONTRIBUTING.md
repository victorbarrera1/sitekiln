# Contributing to sitekiln

Thanks for taking the time to help. Bug reports, ideas and pull requests are all welcome.

## Ground rules

- sitekiln has no runtime dependencies. Please keep it that way; development tools are fine.
- The model writes content, never markup. Changes to what the HTML looks like go in the renderer, with a test.
- Accessibility is a feature, not a nice-to-have. A change that makes the output fail `sitekiln audit --strict` will not be merged.

## Setting up

```bash
git clone https://github.com/victorbarrera1/sitekiln
cd sitekiln
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Before you open a pull request

```bash
python -m pytest
ruff check .
ruff format --check .
```

CI runs the same checks on Linux, macOS and Windows with Python 3.10 to 3.13.

Tests never call a real model. Use the fake server in `tests/fakes.py` for anything that talks to a provider.

## Branches

The project follows git flow:

| Branch | Purpose |
|---|---|
| `main` | Released code only. Every merge is tagged (`v0.1.0`). |
| `develop` | Integration branch. Pull requests go here. |
| `feature/<topic>` | New work, branched from `develop`. |
| `fix/<topic>` | Bug fixes, branched from `develop`. |
| `release/<version>` | Release preparation, merged into `main` and back into `develop`. |
| `hotfix/<version>` | Urgent fixes, branched from `main`. |

Branches are merged with `git merge --no-ff` so the history keeps each piece of work together.

## Commit messages

One topic per commit, in the form `type(scope): description`:

```
feat(audit): detectar iframes sin título
fix(theme): corregir contraste en fondos oscuros
docs(readme): explicar el proveedor openai
test(patch): cubrir move dentro del mismo array
```

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`. Commit messages may be in English or Spanish.

## Reporting a bug

Open an issue with the command you ran, what you expected and what happened. If it concerns a spec, attach the `sitekiln.json` (remove anything private first). For model output, say which provider and model you used.

## Releasing (maintainers)

1. `git checkout -b release/X.Y.Z develop`
2. Update the version in `pyproject.toml` and `src/sitekiln/__init__.py`, and move the `Unreleased` notes in `CHANGELOG.md` under the new version.
3. Merge into `main` with `--no-ff`, tag `vX.Y.Z`, merge back into `develop`.
