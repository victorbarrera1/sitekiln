# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.2] - 2026-12-15

### Fixed

- `sitekiln edit --patch` reports a clear error instead of a traceback when the patch file is not valid JSON.
- The last failed attempt with a model no longer says that sitekiln is asking the model to fix the spec again.
- The spec example in the README links to a page that exists, so it passes `sitekiln check`.
- The README says that `sitemap.xml`, `robots.txt` and canonical tags need `site.url`, and that the `contrast` rule only reads inline colours.

## [0.1.1] - 2026-12-15

### Fixed

- `sitekiln new` and `sitekiln build` no longer crash on Windows when the output folder is on another drive than the working folder.

## [0.1.0] - 2026-12-15

### Added

- `sitekiln.json` spec with nine section types, a JSON Schema (`sitekiln schema`) and semantic checks for link text, alt text, internal links, duplicate slugs and ids.
- Deterministic renderer: static HTML with one stylesheet and no JavaScript, skip link, landmarks, ordered headings, labelled forms, `sitemap.xml`, `robots.txt` and `llms.txt`.
- Palette fixer that measures WCAG contrast and adjusts colours until every pair passes AA.
- Interface strings in English, Spanish, Portuguese and French.
- Providers: Ollama, any OpenAI-compatible endpoint, and an offline drafter that needs no model; `auto` picks Ollama when it is running.
- Repair loop that sends validation errors back to the model until the spec is valid.
- `sitekiln edit`: plain-language changes as RFC 6902 JSON Patches with a reviewable diff.
- `sitekiln audit` for any HTML, with text, JSON and GitHub annotation output, and a composite GitHub Action.
- Commands `new`, `build`, `edit`, `audit`, `check`, `schema` and `serve`.

[Unreleased]: https://github.com/victorbarrera1/sitekiln/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/victorbarrera1/sitekiln/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/victorbarrera1/sitekiln/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/victorbarrera1/sitekiln/releases/tag/v0.1.0
