<p align="center">
  <img src="docs/demo.gif" alt="Terminal recording: sitekiln drafts a two-page site for a coffee shop, builds it with zero accessibility problems, switches it to a dark theme through a reviewed diff, then audits a hand-written page and finds six errors." width="820">
</p>

<h1 align="center">sitekiln</h1>

<p align="center">
  <strong>Describe a site in plain words. A local model writes the content; sitekiln writes the HTML.</strong>
</p>

<p align="center">
  <a href="https://github.com/victorbarrera1/sitekiln/actions/workflows/ci.yml"><img src="https://github.com/victorbarrera1/sitekiln/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-blue.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/dependencies-0-brightgreen.svg" alt="No dependencies">
  <img src="https://img.shields.io/badge/output-no%20JavaScript-brightgreen.svg" alt="No JavaScript in the output">
</p>

---

AI site builders ask a model to write HTML, and the model gets the same things wrong every time: missing alt text, unlabeled form fields, skipped heading levels, links that say "click here", grey text nobody can read. In a test AudioEye published in September 2026, [all 15 sites built by five AI tools failed WCAG Level A](https://venturebeat.com/technology/we-asked-five-ai-tools-to-build-accessible-websites-all-15-sites-failed).

sitekiln splits the job in two:

1. **The model writes a small JSON spec**: page titles, headings, copy, colours. It never writes markup.
2. **sitekiln renders the spec with fixed, tested templates**, so accessibility is built once and can't be forgotten on the next run.

```text
"a coffee shop called Miga in Valparaíso"
        │  local model (Ollama, LM Studio…) or the offline drafter
        ▼
sitekiln.json ── validated against a schema; errors go back to the model until it is valid
        │  deterministic renderer + palette fixer
        ▼
dist/ ── static HTML, one stylesheet, no JavaScript ── audited before you ship
```

## Features

- **Local first.** Works with [Ollama](https://ollama.com), any OpenAI-compatible server (LM Studio, llama.cpp, vLLM) or your own API key. With no model at all, an offline drafter builds a starter site from your brief.
- **The model can't break the markup.** It only fills a typed spec. Invalid answers are sent back with the exact errors (`/pages/0/sections/2/cta/label: link text 'Click here' does not say where it goes`) until they pass.
- **Accessible by construction.** One `<h1>` per page, ordered headings, skip link, landmarks, labelled forms, `aria-current` navigation, `<details>` FAQs, visible focus, reduced motion, 44 px touch targets.
- **Contrast is measured, not hoped for.** The palette is checked with the WCAG formula and nudged until every pair passes AA (4.5:1). sitekiln tells you what it changed.
- **Edits are diffs.** `sitekiln edit "make it dark"` turns your request into a [JSON Patch](https://datatracker.ietf.org/doc/html/rfc6902), shows the diff of the spec and only then rebuilds. No regenerating the whole site to change a colour.
- **An audit you can use on any site.** `sitekiln audit` checks any HTML (yours, a template's, another AI tool's) and has a GitHub Action that annotates pull requests.
- **Small, boring output.** About 8 KB for a two-page site. `llms.txt` and Open Graph tags included; set `site.url` in the spec to also get `sitemap.xml`, `robots.txt` and canonical tags.
- **Zero dependencies.** Python standard library only, Python 3.10+, Linux, macOS and Windows.

## Install

```bash
pipx install git+https://github.com/victorbarrera1/sitekiln
```

or run it without installing (needs [uv](https://docs.astral.sh/uv/)):

```bash
uvx --from git+https://github.com/victorbarrera1/sitekiln sitekiln --help
```

## Quick start

```bash
# 1. Draft and build (uses Ollama if it is running, the offline drafter otherwise)
sitekiln new 'a coffee shop called "Miga" in Valparaíso'

# 2. Look at it
sitekiln serve site            # http://127.0.0.1:8000

# 3. Change it in plain words; you see the diff of the spec before it is rebuilt
cd site
sitekiln edit "add a pricing section"
sitekiln edit "change the primary colour to #0f766e" --dry-run

# 4. Ship the dist/ folder anywhere: GitHub Pages, Netlify, Cloudflare Pages, a USB stick
```

Write the brief in Spanish and you get a Spanish site (`<html lang="es">`, "Saltar al contenido", labels in Spanish). English, Spanish, Portuguese and French interface strings are built in; with a model, the content can be in any language.

## Choosing a model

| Provider | Command | Needs |
|---|---|---|
| `auto` (default) | `sitekiln new "..."` | Uses Ollama if it answers on `localhost:11434`, otherwise `offline` |
| `ollama` | `sitekiln new "..." --provider ollama --model qwen2.5:7b` | [Ollama](https://ollama.com) and a pulled model |
| `openai` | `sitekiln new "..." --provider openai --base-url http://localhost:1234/v1 --model local` | Any OpenAI-compatible endpoint; set `OPENAI_API_KEY` for hosted ones |
| `offline` | `sitekiln new "..." --provider offline` | Nothing. Keyword-based starter site and simple edits |

Settings can also come from the environment: `SITEKILN_PROVIDER`, `SITEKILN_MODEL`, `SITEKILN_BASE_URL`, `SITEKILN_API_KEY` (or `OPENAI_API_KEY`), `OLLAMA_HOST`, `SITEKILN_TIMEOUT`.

Smaller models make more mistakes in the spec. sitekiln sends the validation errors back up to `--retries` times (default 2) before it gives up, and nothing is written until the spec is valid.

The offline drafter never invents reviews, prices or contact details: it uses `hello@example.com` and clearly marked placeholder prices, and leaves testimonials out.

## The spec

Everything lives in one file, `sitekiln.json`, that you can commit, review and edit by hand.

```json
{
  "version": 1,
  "site": { "name": "Miga", "description": "Coffee and bread in Valparaíso.", "lang": "en" },
  "theme": { "primary": "#9a3412", "background": "#fffaf3", "text": "#2b1d12", "font": "serif" },
  "pages": [
    {
      "slug": "index",
      "title": "Miga",
      "sections": [
        { "type": "hero", "heading": "Miga", "subheading": "Good coffee, fresh bread.",
          "cta": { "label": "See opening hours", "href": "contact" } },
        { "type": "faq", "heading": "Questions",
          "items": [{ "question": "Do you have oat milk?", "answer": "Yes, at no extra cost." }] }
      ]
    },
    {
      "slug": "contact",
      "title": "Contact",
      "sections": [
        { "type": "contact", "heading": "Opening hours", "email": "hello@example.com",
          "hours": ["Every day, 8:00 to 19:00"], "address": "Valparaíso" }
      ]
    }
  ]
}
```

Section types: `hero`, `features`, `text`, `pricing`, `faq`, `testimonials`, `gallery`, `contact` (with an optional form posting to Formspree, a mailto or your own endpoint) and `cta`. Run `sitekiln schema` for the full JSON Schema; editors like VS Code can use it for autocompletion.

Besides the schema, `sitekiln check` catches what a schema can't: generic link text, alt text like `"photo"` or `"img_123.jpg"`, links to pages that don't exist, duplicate slugs and ids, and a missing home page.

A complete example is in [`examples/miga`](examples/miga/sitekiln.json).

## Auditing any site

```bash
sitekiln audit dist/                      # text report, exit code 1 on errors
sitekiln audit page.html --format json    # for scripts
sitekiln audit public/ --strict           # fail on warnings too
```

| Rule | Level | WCAG |
|---|---|---|
| `html-lang` page language missing | error | 3.1.1 |
| `document-title` no `<title>` | error | 2.4.2 |
| `img-alt` image without `alt` | error | 1.1.1 |
| `form-label` field without a label | error | 1.3.1 |
| `link-name` / `button-name` empty link or button | error | 2.4.4 / 4.1.2 |
| `zoom` viewport blocks zooming | error | 1.4.4 |
| `contrast` inline text and background colours below 4.5:1 | error | 1.4.3 |
| `frame-title`, `empty-heading`, `input-image-alt` | error | 4.1.2 / 1.3.1 / 1.1.1 |
| `link-text` "click here", "read more", "aquí"… | warning | 2.4.4 |
| `heading-order`, `h1`, `main-landmark` | warning | 1.3.1 |
| `img-alt-filename`, `duplicate-id`, `positive-tabindex`, `viewport` | warning | 1.1.1 / – / 2.4.3 / – |

It is a static check: it can't see colours set in stylesheets, content added by scripts, or whether alt text is accurate. A clean report is a floor, not a certificate; test with a screen reader before you promise compliance.

### GitHub Action

```yaml
- uses: victorbarrera1/sitekiln@v0.1.2
  with:
    paths: _site          # files or folders, separated by spaces
    strict: "false"       # "true" fails on warnings too
```

Problems show up as annotations on the pull request.

## Commands

| Command | What it does |
|---|---|
| `sitekiln new BRIEF [-o DIR] [--lang es]` | Draft `sitekiln.json`, build `dist/` and audit it |
| `sitekiln edit TEXT [--dry-run]` | Ask for a change, show the spec diff, apply, rebuild |
| `sitekiln edit --patch FILE` | Apply a JSON Patch you wrote yourself |
| `sitekiln build [SPEC] [-o DIR]` | Render a spec |
| `sitekiln check [SPEC]` | Validate a spec |
| `sitekiln audit PATHS…` | Audit any HTML files or folders |
| `sitekiln schema` | Print the JSON Schema |
| `sitekiln serve [DIR]` | Preview locally |

## How it compares

| | sitekiln | Prompt-to-app builders (v0, bolt, Lovable, Dyad, open-lovable) | Static site generators (Hugo, Astro, Eleventy) |
|---|---|---|---|
| Who writes the HTML | Fixed templates | The model, every time | You or a theme |
| Runs with a local model | Yes, or no model at all | Some (Dyad, bolt.diy) | No AI |
| Output | Static HTML, no JS | React apps | Static HTML |
| Accessibility | Built in, measured, audited | Depends on the run | Depends on the theme |
| Changes | Reviewed JSON Patch diffs | Regenerated code | Hand edits |
| Best for | Small business, event, personal and project pages | Web apps and prototypes | Blogs and docs |

sitekiln is deliberately narrow: no blog engine, no CMS, no client-side app. If you need those, use the tools above.

## Roadmap

- More section types (team, map embed with a text alternative, logo cloud, timeline).
- Image hints: let the model suggest photos while you supply the files and alt text.
- `sitekiln import page.html` to turn an existing page into a spec.
- Theme presets and dark-mode variants from one palette.

Ideas and bug reports are welcome in [issues](https://github.com/victorbarrera1/sitekiln/issues).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The short version: branch from `develop`, add a test, run `python -m pytest` and `ruff check .`, and open a pull request against `develop`.

## License

[MIT](LICENSE) © Víctor Barrera
