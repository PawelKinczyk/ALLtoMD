# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

AllTOMd — desktop app (Python 3.14 + PyQt6) that bulk-converts folders of documents (PDF, Office,
images, email, archives, ...) into an Obsidian-flavored Markdown vault, with OCR (Tesseract) and
optional AI-generated tags/summaries. `app/core/` is pure Python with zero PyQt6 dependency, so the
GUI (`main.py`) and the headless CLI (`cli.py`) both drive the exact same scan/convert/search engine
— the CLI is not a reimplementation.

## Commands

```bash
pip install -r requirements.txt          # full install (GUI + core)
pip install -r requirements-core.txt     # headless/CLI-only install (no PyQt6/PyInstaller)

python main.py                                                    # run GUI
python cli.py ./documents --output ./vault --ocr-lang pol+eng --moc   # run CLI (files/folders/globs)
pip install -e .                          # installs the `alltomd` console command (pyproject.toml)
alltomd --check --json                    # OCR languages / LibreOffice / local LLM status

pytest                    # run full test suite (tests/)
pytest tests/test_scan.py                       # single test file
pytest tests/test_scan.py::test_name -v          # single test

.\scripts\download_tesseract.ps1   # fetch Tesseract OCR + tessdata into vendor/ (needed before build)
.\scripts\build.ps1                 # PyInstaller build → dist/AllTOMd/AllTOMd.exe (+ Inno Setup installer)
```

No lint/format config is checked into the repo.

## Architecture

```
app/
├── core/                # Pure-Python core — zero PyQt6, shared by GUI and CLI
│   ├── scan.py          # Recursive directory scan + file classification (ThreadPoolExecutor, MAX_SCAN_WORKERS)
│   ├── pipeline.py      # ConversionPipeline — orchestrates conversion, OCR, AI, MOC, writing
│   ├── xml_workers.py   # ProcessPoolExecutor for GIL-bound DOCX/XLSX/PPTX parsing (opt-in)
│   ├── batch.py         # Multi-input collection: files+dirs+globs → FileItems + common base dir, include/exclude/ext filters
│   ├── settings.py      # Read GUI settings without PyQt6 (registry/QSettings or exported JSON) → CLI options
│   ├── capabilities.py  # --check: Tesseract + languages, LibreOffice, local LLM servers, formats
│   ├── vault.py         # Vault register (.alltomd/manifest.json), sync status, orphans/prune → .trash, inbox, external files
│   └── search.py        # Full-text vault search (grep backend, pure-Python fallback)
├── models/file_item.py   # FileItem, FileType, DrawingMode
├── converters/           # Per-format converters (BaseConverter + registry)
│   ├── base.py           # BaseConverter (convert(item) -> ConvertResult), shared OCR/page-join helpers
│   ├── pdf.py, image.py, docx.py, xlsx.py, pptx.py, text.py, email.py
│   └── odf.py            # LibreOfficeConverter — .odt/.ods/.odp + legacy .doc/.xls (soffice headless)
│   └── registry.py       # get_converter(file_type) -> BaseConverter, via _REGISTRY dict
├── workers/              # PyQt6 worker threads (thin wrappers around app/core/) — GUI only
│   ├── scanner.py, converter.py (MAX_WORKERS = CPU-1), preview_worker.py
├── tabs/                 # UI tabs: setup, progress, preview, search
├── utils/
│   ├── markdown_gen.py, moc.py, metadata.py, change_detection.py, hash_utils.py
│   ├── pdf_utils.py, image_utils.py, extract_attachments.py, archive_utils.py
│   ├── ocr_engine.py      # Tesseract discovery (bundled/PATH/typical dirs) + OCR execution
│   ├── llm.py            # AI client (OpenAI/Ollama/LM Studio, OpenAI-compatible endpoint)
│   ├── crypto.py          # API key encryption (base64 XOR or keyring)
│   ├── templates.py, i18n.py (PL/EN)
├── main_window.py        # GUI main window
└── ui/ribbon.py, theme.py # Obsidian-style ribbon, dark/light QSS theme
```

To add support for a new file format: add a `FileType` in `app/models/file_item.py`, implement a
`BaseConverter` subclass in `app/converters/`, and register it in `app/converters/registry.py`'s
`_REGISTRY` dict. `ConversionPipeline` (`app/core/pipeline.py`) then picks it up automatically via
`get_converter()`.

### Data flow

`scan_directory()` → list of `FileItem` (classified by `FileType`) → `ConversionPipeline.execute()`
per item: `get_converter(file_type)` → `converter.convert(item)` → `ConvertResult` (content + OCR
flag + page count + embedded images) → `markdown_gen` builds frontmatter/body → optional AI
tags/summary via `utils/llm.py` → written to the output vault, with change detection
(mtime + SHA-256, `utils/change_detection.py`) controlling skip/overwrite behavior. `utils/moc.py`
generates per-folder `_index.md` when enabled.

The GUI (`main_window.py` → `workers/converter.py`) and the CLI (`cli.py`) both just construct a
`ConversionPipeline` with the same parameters and call `.execute()` — CLI flags map ~1:1 to
`ConversionPipeline` constructor args.

### Notable conventions

- Note titles are always derived from the filename with the real extension stripped
  (`report.pdf` → `report`); dot-replacement in multi-dot filenames is opt-in, never automatic.
- Embedded images (DOCX/PPTX/PDF) are placed inline at their original position as vault-relative
  `![[...]]` links resolved from the `.md` file's own location, not the vault root. This can be
  disabled entirely via `ConversionPipeline(extract_images=False)` / CLI `--no-extract-images`;
  or, when images should still be extracted but not kept in the text flow,
  `ConversionPipeline(embed_images_inline=False)` / CLI `--no-inline-images` collects them all
  in a trailing `## Osadzone obrazy` section instead.
- Legacy `.doc`/`.xls` reuse the ODF LibreOffice-headless converter as-is (`app/converters/odf.py`)
  — LibreOffice auto-detects the source format, so no separate converter class was needed. `.ppt`
  has no converter and is still detected/flagged (`FileType.OLD_DOC`) for manual re-save as `.pptx`.
- AI tag modes (`free`/`restrict`/`extend`) judge each candidate tag true/false against the
  document's actual content via structured output (JSON Schema) — tags are never blindly applied.
- Performance knobs (issue #10): `file_sha256` is memoised per `(path, mtime, size)`; change
  detection short-circuits on size mismatch without reading the file; `scan.py` uses
  `MAX_SCAN_WORKERS` (CPU-1, min 4); OCR downscales to `ocr_max_side` (default 4000 px) and
  honours `ocr_psm`; `process_pool_xml=True` / CLI `--process-pool-xml` routes DOCX/XLSX/PPTX
  above `MIN_PROCESS_BYTES` (256 KB) to `ProcessPoolExecutor` in `core/xml_workers.py`.
- License is AGPL-3.0 (not a preference — inherited from bundled AGPL dependencies PyMuPDF and
  ebooklib), so any modified/redistributed fork must also be AGPL-3.0.
- CLI ↔ GUI parity: every SetupTab option has a CLI flag; option layering in `cli.py` is
  defaults < `--app-settings` < `--config` < explicit flags (parser defaults are all `None` so
  "not given" is detectable). When adding a GUI option, also map its QSettings key in
  `app/core/settings.py` and add the flag + `DEFAULTS` entry in `cli.py`.
- AI backend for the CLI is resolved in `cli.resolve_ai`: `--ai-preset auto` (default) probes
  local Ollama/LM Studio via `GET /v1/models` (`app/utils/llm.detect_local_llm`) and *skips* AI
  (conversion still succeeds) when nothing answers. `AI_PRESETS` lives in `app/utils/llm.py`
  and is shared with the GUI.
- `ConversionPipeline.execute()` returns `files` (per-item status/output/ocr/tags/errors) in
  addition to the counts — the CLI's `--json` report is built from it.
- Vault tracking (`app/core/vault.py`): `ConversionPipeline(track=True)` records every note in
  `<vault>/.alltomd/manifest.json` (source, `origin` batch/external/inbox, attachments). Prune
  only removes `origin == "batch"` notes whose source (under the synced base dir) is gone, and
  moves them to `<vault>/.trash/alltomd-<stamp>/` — never hand-written notes. Notes last written
  from an external/inbox file are skipped by batch syncs (`kept_manual`) unless
  `override_manual=True`. `FileItem.vault_rel` places a file anywhere in the vault (external
  files, inbox, `--replace`); inbox files are always converted and then removed from the vault
  tree (original kept in `_attachments/`). MOC skips dot-folders (`.trash`, `.alltomd`).
- `.claude/skills/alltomd/` is an Agent Skill (SKILL.md + reference.md) for Claude Code / Codex; keep
  it in sync with CLI flags.
- `ROADMAP.md` (Polish) tracks completed/planned phases — good for understanding what exists and
  what was deliberately deferred or cut.

### Environment variables

| Variable | Purpose |
|----------|---------|
| `ALLTOMD_AI_KEY` | API key for AI features (preferred over `--ai-key` CLI flag) |
| `ALLTOMD_LOG_DIR` | Directory for `alltomd.log` (defaults to `%LOCALAPPDATA%\AllTOMd\logs`, `~/.local/state/alltomd` elsewhere — never cwd) |

### CLI exit codes and logging

The CLI logs to a rotating `alltomd.log` (2 MB × 5 backups, `ALLTOMD_LOG_DIR` to relocate) and
exits with:

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | Invalid arguments / input paths (with `--json`: `{"status": "error"}` on stdout) |
| `2` | One or more files errored during conversion |
| `3` | `--ai-required` but no AI backend reachable |
| `130` | Interrupted by SIGINT (Ctrl+C) |

A `SIGINT` handler sets a cancellation flag checked by `ConversionPipeline.execute()` via
`is_cancelled` — GUI close-event uses the same mechanism.
