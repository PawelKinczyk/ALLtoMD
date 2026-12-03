---
name: alltomd
description: Convert documents to Markdown with the AllTOMd CLI — PDF (text and scanned, with OCR), Word/Excel/PowerPoint (.docx/.xlsx/.pptx, legacy .doc/.xls), OpenDocument, images (OCR), HEIC, e-mail (.eml/.msg), EPUB, HTML, RTF, CSV, archives. Use whenever you need to read, extract text from, or convert one or many such files, or build/update an Obsidian vault from a folder of documents — instead of writing ad-hoc code with PyMuPDF, python-docx, pandoc or pytesseract. Supports batch conversion of folders, file lists and glob patterns, optional AI tags/summaries with a local LLM (Ollama/LM Studio) when one is running, and a JSON report. Triggers: "convert to markdown", "extract text from PDF/docx", "OCR this scan", "make an Obsidian vault", "przekonwertuj do markdown", "zrób vault", "wyciągnij tekst z PDF".
---

# AllTOMd — document → Markdown conversion

AllTOMd converts documents into Obsidian-flavoured Markdown (YAML frontmatter + body,
images as `![[...]]` links). One command handles any mix of files, folders and glob
patterns, in parallel, with OCR for scans and images.

## 1. Find the command

Try in order and use the first that works:

1. `alltomd --version` (installed with `pip install` / `pipx install` from the AllTOMd repo)
2. `python <path-to-AllTOMd-repo>/cli.py --version`

If neither works, tell the user AllTOMd is not installed (`pipx install <repo path>`)
rather than falling back silently to other libraries.

**Before a first conversion in a session** (or when OCR/LibreOffice matters), run:

```bash
alltomd --check --json
```

It reports: Tesseract availability and **installed OCR languages**, LibreOffice
(needed for `.doc .xls .odt .ods .odp`), and which local LLM servers are running with
which models. Pick `--ocr-lang` only from the installed languages (e.g. `pol+eng`).

## 2. Choose the mode

| Goal | Command shape |
|------|---------------|
| Read the content of 1–5 files yourself | `alltomd FILE... --stdout --json` → content in `files[].content`, nothing left on disk |
| Build or update a vault / many files | `alltomd PATH... --output VAULT --json` → read the report, then open only the `.md` files you need |
| See what would be converted first (large or unknown folders) | add `--dry-run --json` |
| Use exactly the user's desktop-app setup | add `--app-settings` (still pass `--output` explicitly) |

Rules:
- **Never use `--stdout` for large batches** — it puts every document into your context.
  Convert to a vault and read selectively.
- **Always pass `--output` explicitly** when writing a vault; ask the user where if they
  did not say. Don't write into the source folder.
- **Quote glob patterns** (`"docs/**/*.pdf"`) — the CLI expands them itself (needed on Windows).
- For folders with hundreds of files or scanned PDFs, run `--dry-run` first, tell the user
  the count, and expect OCR to take minutes. Run long jobs in the background if your
  harness allows it.

## 3. Common recipes

```bash
# Several files + a folder into one vault, JSON report
alltomd report.pdf notes.docx ./contracts --output ./vault --json

# Only PDFs and Word files from a tree, skipping drafts
alltomd ./archive --ext pdf,docx --exclude "*draft*" --output ./vault --json

# Scanned documents in Polish + English
alltomd ./scans --ocr-lang pol+eng --output ./vault --json

# Quick read of one document (no files kept)
alltomd invoice.pdf --stdout --json

# Re-run on an existing vault, converting only changed sources
alltomd ./docs --output ./vault --update-mode changed_only --json

# Vault layout: per-folder index notes, folder-based tags, copy originals
alltomd ./docs --output ./vault --moc --folder-tags --folder-tags-depth 2 --copy-originals --json

# Fixed tags and frontmatter attributes on every note
alltomd ./docs --output ./vault --tags "client-x,2026" --attr project=Alpha --attr status=draft --json
```

## 4. Updating an existing vault

AllTOMd tracks the notes it wrote in `<vault>/.alltomd/manifest.json`, so updates are safe:

```bash
# What changed since the last run? (writes nothing)
alltomd ./docs -o ./vault --status --json
#   files[].sync_status: new | changed | unchanged | manual; to_remove: notes whose source is gone

# Apply: convert new + changed, skip unchanged, move removed-source notes to <vault>/.trash/
alltomd ./docs -o ./vault --sync --json

# Raw documents someone dropped straight into the vault → note next to it, file to _attachments/
alltomd -o ./vault --inbox --json

# A file from elsewhere (e.g. a download) into a vault folder
alltomd ~/Downloads/regulamin.pdf -o ./vault --into Klienci/X --json

# A newer version (any file name) replacing an existing note
alltomd ~/Downloads/umowa_v2.pdf -o ./vault --replace Klienci/X/umowa.md --json
```

- Prune only ever removes notes AllTOMd converted from that source folder; hand-written
  notes are never touched, and removal goes to `.trash/` (recoverable) unless `--hard-delete`.
  Show the user `--status` output before running `--sync` if many notes would be removed.
- A note updated with `--into`/`--replace`/`--inbox` is reported as `manual` / `kept_manual`
  by later syncs and is **not** reverted by the older source copy. Use `--override-manual`
  only if the user explicitly wants the source folder version back.
- Pass the same conversion options as the original run (or `--app-settings`), otherwise
  re-converted notes may differ in layout.

## 5. AI tags & summaries (optional, local-first)

Add `--ai-tags` and/or `--ai-summary`. Backend selection (`--ai-preset`, default `auto`):

- `auto` — uses a running **Ollama** (`:11434`) or **LM Studio** (`:1234`), picking a chat
  model from the server's list (or `--ai-model` if given). **If none is running, AI is
  skipped and conversion still succeeds**; the report shows `"ai": {"status": "skipped", "reason": ...}`.
- `ollama` / `lmstudio` — that server only (skipped if down).
- `openai` — needs `ALLTOMD_AI_KEY` in the environment. Use only if the user asks: it sends
  document content to a cloud API.
- `custom` / `--ai-endpoint URL` — any OpenAI-compatible server.

Tag control: `--tags "a,b,c" --ai-tag-mode restrict` (AI picks only from the list),
`extend` (list + new), `free` (default). Lower `--ai-max-chars` (e.g. 8000) for small local models.
Add `--ai-required` only when AI output is mandatory (exit code 3 instead of skipping).

Don't enable AI unless the user wants tags/summaries — it is much slower than conversion.

## 6. Reading the result

`--json` prints one JSON object on stdout (progress/warnings go to stderr):

```json
{
  "status": "ok | partial | interrupted",
  "output": "C:/…/vault", "report": "C:/…/vault/_conversion_report.md",
  "ai":  {"status": "enabled | skipped | off", "model": "…", "reason": "…"},
  "ocr": {"lang": "pol+eng", "missing_languages": []},
  "counts": {"total": 12, "ok": 11, "skipped": 0, "errors": 1, "by_status": {…}},
  "files": [{"source": "…", "output": "….md", "status": "converted", "file_type": "pdf_scan",
             "ocr_used": true, "pages": 3, "images": 2, "tags": [], "summary": "",
             "ai_errors": [], "error": "", "content": "(only with --stdout)"}]
}
```

`files[].status`: `converted`, `reference` (archive/unsupported binary → note with link to
the original), `unchanged` / `skipped_exists` (update modes), `kept_manual` (note was updated
from another file and is protected), `unsupported_legacy` (`.ppt` —
ask the user to re-save as `.pptx`), `unsupported`, `error`.

Exit codes: `0` ok · `1` bad arguments/paths (JSON has `"status": "error"`) · `2` some files
failed (others were converted — report which) · `3` `--ai-required` but no AI backend ·
`130` interrupted.

## 7. Troubleshooting

- `missing_languages` non-empty or "OCR language not installed" warning → re-run with an
  installed language from `--check`, or tell the user to add the tessdata file.
- `.doc/.xls/.odt` errors mentioning `soffice` → LibreOffice is not installed / not on PATH.
- A scanned PDF with empty text → check `ocr_used` and the OCR warnings; try `--dpi 400`
  or `--ocr-psm 6` for single uniform text blocks.
- Large-format drawings/plans: `--drawing-mode right_side` (OCR only the title block) or `skip`.

Full option list: see [reference.md](reference.md) or `alltomd --help`.
