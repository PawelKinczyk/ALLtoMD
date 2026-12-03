# AllTOMd CLI — full option reference

`alltomd [PATH ...] [options]` — PATH = file, folder (recursive) or quoted glob pattern.
Every option of the desktop app has a CLI equivalent; boolean options also accept a
`--no-` form to override `--app-settings` / `--config`.

Precedence: built-in defaults < `--app-settings` < `--config FILE` < explicit flags.

## Inputs & outputs

| Option | Default | Meaning |
|--------|---------|---------|
| `PATH ...` | — | Files, folders, glob patterns (`"**/*.pdf"`) |
| `--source PATH` | — | Same as a positional PATH (older syntax) |
| `--output, -o DIR` | — | Vault directory (optional with `--stdout`) |
| `--base-dir DIR` | common parent of inputs | Folder whose layout is mirrored in the vault |
| `--include GLOB` | — | Keep only matching files (relative path or name). Repeatable |
| `--exclude GLOB` | — | Drop matching files. Repeatable |
| `--ext pdf,docx` | — | Keep only these extensions. Repeatable |

## Settings reuse

| Option | Meaning |
|--------|---------|
| `--app-settings` | Load the settings saved by the AllTOMd desktop app (incl. AI endpoint/model/key). The app's source folder is used only if no PATH is given; its output folder only if `--output` is not given |
| `--config FILE` | Load a JSON file exported with the app's "Export settings" button (never contains the API key) |

## OCR

| Option | Default | Meaning |
|--------|---------|---------|
| `--ocr-lang` | `pol+eng` | Tesseract languages (`+`-joined) |
| `--dpi` | 300 | PDF page render resolution for OCR |
| `--ocr-max-side` | 4000 | Downscale longest side before OCR (0 = off) |
| `--ocr-psm` | 0 | Tesseract page segmentation mode (0 = default) |
| `--tesseract PATH` | auto | Tesseract executable |
| `--drawing-mode` | `full` | Large-format sheets: `full`, `right_side` (title block only), `skip` |

## Conversion

| Option | Default | Meaning |
|--------|---------|---------|
| `--copy-originals` | off | Copy sources to `_attachments/` and link them |
| `--no-extract-images` | images on | Don't extract embedded DOCX/PPTX/PDF images |
| `--no-inline-images` | inline | Put images in a trailing "Osadzone obrazy" section |
| `--process-pool-xml` | off | Process pool for large DOCX/XLSX/PPTX |
| `--update-mode` | `overwrite` | `overwrite`, `changed_only`, `skip` existing notes |
| `--template-dir DIR` | — | Custom `{{placeholder}}` note templates |

## Tags, metadata, vault layout

| Option | Default | Meaning |
|--------|---------|---------|
| `--tags "a,b"` | — | Tags on every note / candidate list for AI tag modes |
| `--attr KEY=VALUE` | — | Extra frontmatter attribute. Repeatable |
| `--moc` | off | `_index.md` (Map of Content) per folder |
| `--folder-tags` | off | Tags from folder names |
| `--folder-tags-depth N` | 1 | Folder levels used as tags |
| `--title-dot-replacement STR` | off | Replace dots in titles |

## AI

| Option | Default | Meaning |
|--------|---------|---------|
| `--ai-tags` / `--ai-summary` | off | Generate tags / summary |
| `--ai-preset` | `auto` (or `custom` with `--ai-endpoint`) | `auto`, `ollama`, `lmstudio`, `openai`, `custom` |
| `--ai-endpoint URL` | preset | OpenAI-compatible base URL |
| `--ai-model NAME` | picked from server | Model id |
| `ALLTOMD_AI_KEY` env | — | API key (preferred over `--ai-key`) |
| `--ai-tag-mode` | `free` | `free`, `restrict`, `extend` |
| `--ai-max-chars N` | 32000 | Characters sent to the model per document |
| `--ai-required` | off | Exit 3 instead of skipping AI when unavailable |

## Vault sync & updates

| Option | Meaning |
|--------|---------|
| `--sync` | `--update-mode changed_only` + `--prune`: convert new/changed, skip unchanged, remove notes whose source was deleted |
| `--prune` | Move notes whose source file is gone (and their attachments) to `<vault>/.trash/alltomd-<time>/` |
| `--hard-delete` | With `--prune`/`--sync`: delete instead of moving to `.trash/` |
| `--inbox` | Also convert raw documents placed inside the vault (in place; file moved to `_attachments/`). Works without PATH |
| `--into VAULT_DIR` | Place notes for the given files into this vault folder (files from outside the source) |
| `--replace NOTE.md` | Convert the single given file into this existing note (keeps the note's name/place) |
| `--override-manual` | Let a sync overwrite notes updated via `--into`/`--replace`/`--inbox` |
| `--status` | Report only: `--sync --inbox --dry-run` |

Register: `<vault>/.alltomd/manifest.json` (note → source, origin `batch`/`external`/`inbox`, attachments).

## Output modes

| Option | Meaning |
|--------|---------|
| `--json` | JSON report on stdout; human output to stderr |
| `--stdout` | Markdown on stdout (with `--json`: `files[].content`); without `--output` uses a temp dir and disables images/originals/MOC |
| `--dry-run` | List what would be converted; write nothing |
| `--check` | Environment report (OCR + languages, LibreOffice, local LLMs, formats) |
| `--quiet` / `--verbose` | Less / more stderr output (`--verbose` shows per-file progress in JSON mode) |

Environment: `ALLTOMD_LOG_DIR` — where `alltomd.log` is written (default: current directory).
