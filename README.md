🇬🇧 English | [🇵🇱 Polski](README.pl.md)

# AllTOMd — Document Folder → Obsidian Vault Converter

**Bulk-convert a folder full of PDFs, Office documents, images and more into an
Obsidian-ready Markdown vault — with OCR, AI tags/summaries, and a headless CLI for
automation.**

A desktop application (Python 3.14 + PyQt6) for bulk-converting folders of documents into
Obsidian-flavored Markdown notes, with a pure-Python core that also powers a headless CLI.

---

## 🚀 Quick start

### Install dependencies

```bash
pip install -r requirements.txt
```

For a headless install (CLI only, no GUI — e.g. a server or NAS), use the lighter core
requirements instead:

```bash
pip install -r requirements-core.txt
```

### Run (GUI)

```bash
python main.py
```

### Run (CLI — no GUI)

```bash
python cli.py ./documents --output ./vault --ocr-lang pol+eng --moc
# or, after `pipx install .`:  alltomd ./documents --output ./vault --json
```

### Build the exe

```powershell
.\scripts\download_tesseract.ps1   # downloads Tesseract OCR into vendor/
.\scripts\build.ps1                 # PyInstaller → dist/AllTOMd/AllTOMd.exe (+ installer)
```

---

## 📄 Supported formats

| Format | Extensions | Method |
|--------|-----------|--------|
| PDF (text) | `.pdf` | PyMuPDF — text extraction |
| PDF (scanned) | `.pdf` | Rendered to image + Tesseract OCR |
| Images | `.jpg`, `.png`, `.tiff`, `.bmp`, `.webp` | Tesseract OCR |
| HEIC | `.heic` | Pillow + Tesseract OCR |
| Word | `.docx` | python-docx → Markdown |
| Excel | `.xlsx` | openpyxl → Markdown table |
| PowerPoint | `.pptx` | python-pptx → Markdown |
| E-mail | `.eml`, `.msg` | stdlib `email` / extract-msg |
| LibreOffice | `.odt`, `.ods`, `.odp` | LibreOffice headless |
| Word (legacy) | `.doc` | LibreOffice headless (same engine as `.odt`) |
| Excel (legacy) | `.xls` | LibreOffice headless (same engine as `.ods`) |
| EPUB | `.epub` | ebooklib + markdownify |
| HTML | `.html`, `.htm` | markdownify |
| RTF | `.rtf` | striprtf |
| CSV | `.csv` | csv → Markdown table |
| TXT/MD | `.txt`, `.md` | Direct read |
| Archives | `.zip`, `.tar`, `.tar.gz`, `.tar.bz2`, `.7z`*, `.rar`* | Contents listed in a reference note (not extracted/converted) |
| Legacy Office (unsupported) | `.ppt` | Detected and flagged — re-save as `.pptx` to convert |

\* `.7z` and `.rar` listing requires the optional `py7zr` / `rarfile` packages.

Any other extension is recognized as **unsupported** and shown dimmed with a warning icon
instead of silently failing.

### Output format

Every source file becomes a `.md` file with YAML frontmatter. Metadata pulled from the source
document (author, title, keywords, EXIF, …), change-detection fingerprints, and an optional
AI summary are all included when available:

```yaml
---
title: "Document name"
source: "path/to/file.pdf"
converted: "2026-07-19"
ocr: false
file_type: pdf_text
pages: 3
large_format: false
source_mtime: "2026-07-18T10:22:00+00:00"
source_hash: "b1946ac9..."
source_size: 48213
tags: ["invoice", "2024"]
metadata:
  author: "Jane Doe"
  title: "Q4 Invoice"
custom:
  project: "AllTOMd"
summary: |-
  Short AI-generated summary of the document.
---
# Document name

> [!info] Original file
> ![[../_attachments/file.pdf]]

> [!summary] AI summary
> Short AI-generated summary of the document.

Document content in Markdown, with embedded images placed inline
as ![[...]] links at the position they originally appeared.
```

Images embedded in DOCX/PPTX/PDF are inserted **inline**, at the position they appear in the
source document, as relative `![[...]]` Obsidian links resolved from the `.md` file's own
location (not the vault root) — any image the converter can't place inline is still appended
in a trailing section so nothing is lost.

---

## 🧩 Architecture

```
app/
├── core/                # Pure-Python core — zero PyQt6, shared by GUI and CLI
│   ├── scan.py          # Recursive directory scan + file classification (ThreadPoolExecutor)
│   ├── pipeline.py      # ConversionPipeline — orchestrates conversion, OCR, AI, MOC, writing
│   └── search.py        # Full-text vault search (grep backend, pure-Python fallback)
├── models/
│   └── file_item.py     # FileItem, FileType, DrawingMode
├── converters/          # Per-format converters (BaseConverter + registry)
│   ├── base.py          # BaseConverter, ConvertResult
│   ├── pdf.py           # PdfConverter
│   ├── image.py         # ImageConverter, HeicConverter
│   ├── docx.py          # DocxConverter
│   ├── xlsx.py          # XlsxConverter
│   ├── pptx.py          # PptxConverter
│   ├── text.py          # TextConverter (TXT, MD, CSV, HTML, RTF, EPUB)
│   ├── email.py         # EmailConverter (.eml, .msg)
│   ├── odf.py           # LibreOfficeConverter (.odt, .ods, .odp)
│   └── registry.py      # get_converter(file_type) → BaseConverter
├── workers/             # PyQt6 worker threads (thin wrappers around app/core/)
│   ├── scanner.py       # GUI scan thread
│   ├── converter.py     # GUI conversion thread (MAX_WORKERS = CPU - 1)
│   └── preview_worker.py # Single-file preview
├── tabs/                # UI tabs
│   ├── setup_tab.py     # Conversion configuration
│   ├── progress_tab.py  # Progress, filtering, stats bar, file list
│   ├── preview_tab.py   # Markdown preview
│   └── search_tab.py    # Full-text search
├── utils/
│   ├── markdown_gen.py       # Markdown/frontmatter generation
│   ├── moc.py                # Map of Content (_index.md)
│   ├── metadata.py           # Source metadata extraction (PDF/DOCX/PPTX/EXIF)
│   ├── change_detection.py   # Change detection (mtime + SHA-256)
│   ├── hash_utils.py         # File hashing helpers
│   ├── pdf_utils.py          # PDF text/page helpers
│   ├── image_utils.py        # Image loading / large-format detection
│   ├── ocr_engine.py          # Tesseract discovery (bundled/PATH/typical dirs) + OCR execution
│   ├── extract_attachments.py # Embedded image extraction (DOCX/PPTX/PDF)
│   ├── archive_utils.py       # Archive content listing (zip/tar/7z/rar)
│   ├── llm.py                 # AI client (OpenAI/Ollama/LM Studio)
│   ├── crypto.py               # API key encryption
│   ├── templates.py            # Template system
│   └── i18n.py                  # Internationalization (PL/EN)
├── main_window.py       # GUI main window
└── ui/
    ├── ribbon.py         # Navigation ribbon (Obsidian-style)
    └── theme.py          # Dark/light theme (QSS)
```

`app/core/` has no PyQt6 dependency, so `cli.py` and the GUI workers both call the same
scan/convert/search logic — the CLI is not a reimplementation, it's the same engine headless.

---

## ✨ Features

### Conversion
- Bulk conversion of entire folders, preserving directory structure
- OCR (pol+eng) for scanned PDFs and images via Tesseract
- Inline placement of embedded images at their original position (DOCX/PPTX/PDF), as
  vault-relative `![[...]]` links — detection and placement can be disabled entirely
- Large-format drawings handled as full page / side-table / skip
- Copying original source files into `_attachments/`
- Source metadata extraction (author, title, keywords, EXIF) into frontmatter
- Note titles are always derived from the filename with its real extension stripped
  (`report.pdf` → `report`); optionally, remaining dots in multi-dot filenames
  (`spec.v1.2.draft.docx`) can be replaced with a safe character — disabled by default
- Change detection (mtime + SHA-256) to skip unchanged files on re-runs
- Archive files (`.zip`/`.tar`/`.7z`/`.rar`) listed as reference notes; legacy `.ppt`
  detected and flagged instead of silently failing

### AI / LLM
- Auto-generated tags and summaries via a pluggable AI client
- Works with OpenAI, Ollama (local), or LM Studio (local)
- Tag mode: **free** (AI invents its own tags), **restrict** (AI only picks from your
  user-defined tag list, judged per document), or **extend** (list + AI may add new ones) —
  each candidate tag is judged true/false against the document's actual content via
  structured output (JSON Schema), not blindly applied to every note
- Encrypted local storage of the API key

### Automation
- **CLI** — `alltomd PATH... --output ...` for cron jobs / scripts / headless servers / AI agents
- **MOC** — automatic `_index.md` folder indexes with wiki-links
- **Conversion report** — `_conversion_report.md` written after every run

### UI/UX
- Obsidian-style ribbon with dark/light theme
- Markdown preview with frontmatter highlighting
- Full-text search across the converted vault
- Filter bar (text + file type) and live stats bar in the progress view
- Drag & drop of folders and individual files
- "Open in Obsidian" button
- i18n: Polish / English
- Settings export/import (JSON)

---

## ⌨️ CLI

Install the `alltomd` command (headless engine, no PyQt6) — or run `python cli.py` from the
repo with the same arguments:

```bash
pipx install .            # or: pip install .
```

Any mix of files, folders and (quoted) glob patterns, converted in one batch:

```bash
alltomd ./documents report.pdf "scans/**/*.jpg" --output ./vault \
  --ocr-lang pol+eng --copy-originals --update-mode changed_only \
  --tags "important, 2024" --attr project=Alpha \
  --moc --folder-tags --folder-tags-depth 2 \
  --ai-tags --ai-summary            # local Ollama/LM Studio if running, else skipped
```

Every option of the desktop app has a CLI flag (drawing mode, custom attributes, AI preset,
tag mode, context length, Tesseract path…). Useful extras:

| Option | Purpose |
|--------|---------|
| `--app-settings` | Reuse the settings saved by the desktop app; explicit flags still win |
| `--config FILE` | Reuse a JSON file from the app's "Export settings" |
| `--include` / `--exclude GLOB`, `--ext pdf,docx` | Pick which files of a tree to convert |
| `--json` | Machine-readable report on stdout (per-file status, output path, OCR, tags, errors) |
| `--stdout` | Print the Markdown itself (no `--output` needed — nothing is kept on disk) |
| `--dry-run` | List what would be converted, write nothing |
| `--check` | Tesseract + installed OCR languages, LibreOffice, running local LLMs |
| `--ai-preset auto\|ollama\|lmstudio\|openai\|custom` | AI backend; `auto` (default) skips AI when no local server runs |

Full option table: [`.claude/skills/alltomd/reference.md`](.claude/skills/alltomd/reference.md) or `alltomd --help`.
The older `--source DIR --output DIR` syntax and `--ai-auto-tags/--ai-auto-summary` still work.

The CLI installs a `SIGINT` handler for graceful cancellation and logs to a rotating
`alltomd.log` in `%LOCALAPPDATA%\AllTOMd\logs` (`~/.local/state/alltomd` elsewhere;
`ALLTOMD_LOG_DIR` overrides). Exit codes: `0` ok, `1` invalid arguments/paths, `2` some files
failed, `3` `--ai-required` but no AI backend, `130` interrupted.

### 🔄 Keeping a vault up to date

AllTOMd keeps a register of the notes it wrote in `<vault>/.alltomd/manifest.json`: each
note's source file, where it came from and which attachments belong to it. That makes
updates safe:

| Situation | Desktop app | CLI |
|-----------|-------------|-----|
| New / changed / deleted files in the source folder | After **Scan**, the list shows *New*, *Changed*, *Unchanged* and red *To remove* rows. Unchecked rows are left alone; checked *To remove* notes go to the vault's `.trash/` with their attachments | `--sync` (= `--update-mode changed_only --prune`) |
| See what would change without writing | the scan list itself | `--status` |
| A file from elsewhere (e.g. Downloads) | **➕ Add files from elsewhere…** → vault folder | `--into VAULT_DIR` |
| A newer version of a document, under another name | **➕ Add files…** → *Replace note…* | `--replace path/note.md` |
| Someone dropped a raw PDF/DOCX straight into the vault | **📥 Vault inbox** — the note is created next to it, the file moves to `_attachments/` | `--inbox` |

Only notes AllTOMd converted from the scanned folder can be removed; hand-written notes
are never touched. A note updated from an external or inbox file is marked
*Updated manually* and is **not reverted** by the older copy still in the source folder
(`--override-manual` to force). Copied originals in `_attachments/` are now refreshed
when the source changes. Notes converted before this version are adopted into the
register on the first sync.

Scheduled sync (Windows Task Scheduler, cron):
`alltomd D:\Docs -o D:\Vault --sync --inbox --app-settings --json --quiet`

### 🤖 Using AllTOMd from AI agents (Claude Code, Codex)

[`.claude/skills/alltomd/`](.claude/skills/alltomd/SKILL.md) is an [Agent Skill](https://agentskills.io) that
teaches coding agents to convert documents with AllTOMd instead of ad-hoc PyMuPDF/python-docx
code: which mode to use (`--stdout --json` for a few files, a vault + `--json` report for
batches), how AI falls back, how to read the report and exit codes.

Install the `alltomd` command first, then copy the skill folder:

| Agent | Skill location |
|-------|----------------|
| Claude Code | `~/.claude/skills/alltomd/` (all projects) or `<project>/.claude/skills/alltomd/` |
| Codex CLI / app | `~/.codex/skills/alltomd/` |

The skill needs an agent that can run local commands. Chat apps whose tools run in a cloud
sandbox (e.g. Claude Desktop chat) can't reach a locally installed CLI.

---

## 🧪 Tests

```bash
pip install pytest
pytest
```

The suite (`tests/`) covers scanning/classification, the conversion pipeline end-to-end,
Markdown/frontmatter generation, MOC generation, change detection, and AI-summary heuristics.

---

## 📦 Building the exe

### Requirements

- Windows 10/11 64-bit
- Python 3.14+
- [Inno Setup](https://jrsoftware.org/isinfo.php) (optional, for the installer)

### Steps

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Download Tesseract OCR
.\scripts\download_tesseract.ps1

# 3. Build
.\scripts\build.ps1

# Output:
# dist\AllTOMd\AllTOMd.exe           — the app (runs directly)
# installer\AllTOMd-Setup-1.0.0.exe  — installer (if Inno Setup is available)
```

---

## 🔧 System requirements

### Running from source
- Python 3.14+
- Tesseract OCR 5.x (pol + eng)
- Dependencies from `requirements.txt` (or `requirements-core.txt` for CLI-only/headless use)

### Running the exe
- Windows 10/11 64-bit
- Nothing else — Tesseract and Python are bundled

### Optional
- LibreOffice (for `.odt`/`.ods`/`.odp`/`.doc`/`.xls`)
- `py7zr` / `rarfile` (to list contents of `.7z` / `.rar` archives)
- An OpenAI API key or a local Ollama/LM Studio instance (for AI features)

---

## 📄 License

[GNU AGPL-3.0](LICENSE) — Copyright (C) 2026 Paweł Kińczyk.

The project is copyleft-licensed because it bundles two AGPL-3.0-licensed dependencies,
[PyMuPDF](https://github.com/pymupdf/PyMuPDF) (PDF handling) and
[ebooklib](https://github.com/aerkalov/ebooklib) (EPUB handling) — mixing permissively-licensed
code with AGPL dependencies still makes the combined work AGPL. In practice, for a desktop app
distributed as-is, this mainly means: if you modify and redistribute AllTOMd, your modified
source must also be made available under AGPL-3.0.
