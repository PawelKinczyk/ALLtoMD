"""AllTOMd CLI – convert documents to an Obsidian vault without a GUI.

Built for people *and* for AI agents (Claude Code, Codex, …): it accepts any mix
of files, folders and glob patterns, can reuse the desktop app's settings, and
can emit a machine-readable JSON report or the Markdown itself on stdout.

Usage:
    alltomd ./docs --output ./vault
    alltomd report.pdf "scans/*.jpg" ./contracts --output ./vault --json
    alltomd ./docs --output ./vault --app-settings          # same setup as the GUI
    alltomd invoice.pdf --stdout                             # Markdown to stdout, no vault
    alltomd ./docs --output ./vault --ai-tags --ai-summary   # local LLM if running, else skipped
    alltomd ./docs --output ./vault --dry-run --json         # what would be converted
    alltomd --check --json                                   # OCR / LibreOffice / local LLM status
    alltomd ./docs -o ./vault --sync --json                  # update changed, add new, trash removed
    alltomd -o ./vault --inbox                               # convert raw PDFs/DOCX dropped into the vault
    alltomd ~/Downloads/umowa.pdf -o ./vault --into Klienci/X        # add a file from elsewhere
    alltomd ~/Downloads/umowa_v2.pdf -o ./vault --replace Klienci/X/umowa.md
    alltomd ./docs -o ./vault --status --json                # what is new/changed/removed/in inbox

    (``python cli.py ...`` works the same without installing the package.)

Exit codes: 0 ok · 1 invalid arguments/inputs · 2 some files failed ·
            3 --ai-required but no AI backend available · 130 interrupted.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import signal
import sys
import tempfile
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Global flag for graceful shutdown on SIGINT
_cancelled = False


def _handle_sigint(signum, frame):
    global _cancelled
    _cancelled = True
    print("\nInterrupted — finishing current files…", file=sys.stderr)


signal.signal(signal.SIGINT, _handle_sigint)

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_FILE_ERRORS = 2
EXIT_AI_UNAVAILABLE = 3
EXIT_INTERRUPTED = 130

# Option defaults. The parser itself defaults everything to None so we can tell
# "flag not given" apart from "flag given with the default value" — needed to
# layer: built-in defaults < app settings < --config file < explicit flags.
DEFAULTS: dict = {
    "source": None,
    "output": None,
    "base_dir": None,
    "include": [],
    "exclude": [],
    "ext": [],
    "ocr_lang": "pol+eng",
    "dpi": 300,
    "ocr_max_side": 4000,
    "ocr_psm": 0,
    "tesseract": None,
    "drawing_mode": "full",
    "copy_originals": False,
    "extract_images": True,
    "embed_images_inline": True,
    "process_pool_xml": False,
    "update_mode": "overwrite",
    "tags": "",
    "attrs": {},
    "moc": False,
    "folder_tags": False,
    "folder_tags_depth": 1,
    "title_dot_replacement": "",
    "template_dir": None,
    "ai_preset": None,
    "ai_endpoint": "",
    "ai_key": "",
    "ai_model": "",
    "ai_auto_tags": False,
    "ai_auto_summary": False,
    "ai_tag_mode": "free",
    "ai_max_chars": 32_000,
    "ai_required": False,
}


def _version() -> str:
    try:
        from app import __version__
        return __version__
    except Exception:
        return "unknown"


def _default_log_dir() -> Path:
    """ALLTOMD_LOG_DIR, else a per-user folder — never the caller's cwd, so an
    agent running the CLI inside some project doesn't litter it with logs."""
    env = os.environ.get("ALLTOMD_LOG_DIR")
    if env:
        return Path(env)
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "AllTOMd" / "logs"
    state = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(state) / "alltomd"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="alltomd",
        description="Convert documents (PDF, Office, images, e-mail, …) to an "
                    "Obsidian-flavoured Markdown vault. Accepts any mix of files, "
                    "folders and glob patterns.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Exit codes: 0 ok, 1 bad input, 2 some files failed, "
               "3 --ai-required but AI unavailable, 130 interrupted.",
        argument_default=None,
    )
    B = argparse.BooleanOptionalAction
    p.add_argument("--version", action="version", version=f"alltomd {_version()}")

    g = p.add_argument_group("inputs & outputs")
    g.add_argument("inputs", nargs="*", metavar="PATH",
                   help="Files, folders or glob patterns (quoted, e.g. \"docs/**/*.pdf\") "
                        "to convert. Folders are scanned recursively.")
    g.add_argument("--source", type=str,
                   help="Source folder or file (same as a positional PATH; kept for "
                        "backward compatibility)")
    g.add_argument("--output", "-o", type=Path,
                   help="Output vault directory. Optional with --stdout (a temporary "
                        "directory is used and removed afterwards).")
    g.add_argument("--base-dir", type=Path,
                   help="Folder whose layout is mirrored in the vault. Default: the "
                        "common parent of all inputs (a single folder input is its own base).")
    g.add_argument("--include", action="append", metavar="GLOB",
                   help="Only convert files matching this pattern (relative path or "
                        "file name, e.g. '*.pdf', 'contracts/**'). Repeatable.")
    g.add_argument("--exclude", action="append", metavar="GLOB",
                   help="Skip files matching this pattern. Repeatable.")
    g.add_argument("--ext", action="append", metavar="EXT[,EXT]",
                   help="Only convert these extensions, e.g. --ext pdf,docx. Repeatable.")

    g = p.add_argument_group("settings")
    g.add_argument("--app-settings", action="store_true",
                   help="Start from the settings saved by the AllTOMd desktop app "
                        "(OCR, images, tags, MOC, AI, …). Explicit flags still win. "
                        "The app's source folder is used only when no PATH is given.")
    g.add_argument("--config", type=Path, metavar="FILE",
                   help="Start from a JSON settings file exported from the app "
                        "('Export settings'). Applied after --app-settings.")

    g = p.add_argument_group("OCR")
    g.add_argument("--ocr-lang", help="Tesseract language(s), e.g. pol+eng (default: pol+eng)")
    g.add_argument("--dpi", type=int, help="DPI for PDF page rendering (default: 300)")
    g.add_argument("--ocr-max-side", type=int,
                   help="Downscale so the longest side is at most N px before OCR "
                        "(0 = no limit, default: 4000)")
    g.add_argument("--ocr-psm", type=int,
                   help="Tesseract page-segmentation mode (--psm); 0 = Tesseract default")
    g.add_argument("--tesseract", metavar="PATH",
                   help="Path to tesseract executable (default: auto-detect)")
    g.add_argument("--drawing-mode", choices=["full", "right_side", "skip"],
                   help="Large-format drawings/plans: full = OCR the whole sheet, "
                        "right_side = OCR only the title block, skip = no OCR "
                        "(default: full)")

    g = p.add_argument_group("conversion")
    g.add_argument("--copy-originals", action=B,
                   help="Copy source files into _attachments/ (default: off)")
    g.add_argument("--extract-images", action=B,
                   help="Extract embedded images from DOCX/PPTX/PDF (default: on; "
                        "--no-extract-images to disable)")
    g.add_argument("--inline-images", dest="embed_images_inline", action=B,
                   help="Place extracted images inline at their original position "
                        "(default: on; --no-inline-images collects them in a trailing "
                        "'Osadzone obrazy' section)")
    g.add_argument("--process-pool-xml", action=B,
                   help="Convert large DOCX/XLSX/PPTX in a process pool (bypasses the GIL)")
    g.add_argument("--update-mode", choices=["overwrite", "changed_only", "skip"],
                   help="Existing .md files: overwrite (default), changed_only "
                        "(re-convert only changed sources), skip")
    g.add_argument("--template-dir", type=Path,
                   help="Directory with custom {{placeholder}} templates")

    g = p.add_argument_group("tags, metadata & vault layout")
    g.add_argument("--tags", help="Comma-separated tags added to every note "
                                  "(or the candidate list for --ai-tag-mode restrict/extend)")
    g.add_argument("--attr", action="append", metavar="KEY=VALUE",
                   help="Custom frontmatter attribute added to every note. Repeatable.")
    g.add_argument("--moc", action=B, help="Generate a Map of Content (_index.md) per folder")
    g.add_argument("--folder-tags", action=B, help="Derive tags from the folder hierarchy")
    g.add_argument("--folder-tags-depth", type=int,
                   help="How many folder levels become tags (default: 1)")
    g.add_argument("--title-dot-replacement", metavar="STR",
                   help="Replace dots in note titles with STR (e.g. '_'). Off by default.")

    g = p.add_argument_group("AI tags & summaries (OpenAI-compatible; local models supported)")
    g.add_argument("--ai-tags", dest="ai_auto_tags", action=B,
                   help="Generate tags with an LLM")
    g.add_argument("--ai-summary", dest="ai_auto_summary", action=B,
                   help="Generate a summary with an LLM")
    # Backward-compatible spellings
    g.add_argument("--ai-auto-tags", dest="ai_auto_tags", action="store_const",
                   const=True, help=argparse.SUPPRESS)
    g.add_argument("--ai-auto-summary", dest="ai_auto_summary", action="store_const",
                   const=True, help=argparse.SUPPRESS)
    g.add_argument("--ai-preset", choices=["auto", "ollama", "lmstudio", "openai", "custom"],
                   help="auto (default when no --ai-endpoint): use a running local "
                        "Ollama or LM Studio, otherwise skip AI. ollama/lmstudio: that "
                        "local server (skipped if not running). openai: needs a key. "
                        "custom: --ai-endpoint.")
    g.add_argument("--ai-endpoint", help="OpenAI-compatible base URL (implies --ai-preset custom)")
    g.add_argument("--ai-key", help="API key (prefer the ALLTOMD_AI_KEY env var)")
    g.add_argument("--ai-model", help="Model name (default: picked from the server's model list)")
    g.add_argument("--ai-tag-mode", choices=["free", "restrict", "extend"],
                   help="free: AI adds its own tags to --tags; restrict: AI picks only "
                        "from --tags; extend: AI picks from --tags and may add new ones")
    g.add_argument("--ai-max-chars", type=int,
                   help="Max document characters sent to the model (default: 32000)")
    g.add_argument("--ai-required", action=B,
                   help="Fail with exit code 3 instead of skipping AI when no backend "
                        "is available")

    g = p.add_argument_group("vault sync & updates")
    g.add_argument("--sync", action="store_true",
                   help="Synchronise the vault with the source: convert new and changed "
                        "files, skip unchanged ones (--update-mode changed_only) and move "
                        "notes whose source file was deleted to the vault's .trash/ "
                        "(same as --update-mode changed_only --prune)")
    g.add_argument("--prune", action="store_true",
                   help="Move notes whose source file no longer exists (and their "
                        "attachments) to <vault>/.trash/. Only notes AllTOMd converted "
                        "from this source folder are affected, never hand-written notes.")
    g.add_argument("--hard-delete", action="store_true",
                   help="With --prune/--sync: delete instead of moving to .trash/")
    g.add_argument("--inbox", action="store_true",
                   help="Also convert raw documents (PDF, DOCX, XLSX, …) placed directly "
                        "inside the --output vault: the note is created next to it (an "
                        "existing note of the same name is updated) and the file is moved "
                        "to _attachments/. Can be used without any PATH.")
    g.add_argument("--into", metavar="VAULT_DIR",
                   help="Put the notes for the given files into this vault folder "
                        "(relative to --output) — for files from outside the source folder, "
                        "e.g. a download. A note with the same name is replaced.")
    g.add_argument("--replace", metavar="NOTE",
                   help="Convert the single given file into this existing note "
                        "(vault-relative .md path), e.g. a newer version with another "
                        "file name. Old attachments of the note are moved to .trash/.")
    g.add_argument("--override-manual", action="store_true",
                   help="Let a folder sync overwrite notes that were updated from an "
                        "external or inbox file (by default those are kept)")
    g.add_argument("--status", action="store_true",
                   help="Report only (no writes): which files are new / changed / "
                        "unchanged, which notes would be removed, what is waiting in the "
                        "vault inbox. Same as --sync --inbox --dry-run.")

    g = p.add_argument_group("output modes (for scripts and AI agents)")
    g.add_argument("--json", action="store_true",
                   help="Print a machine-readable JSON report on stdout (progress goes "
                        "to stderr)")
    g.add_argument("--stdout", action="store_true",
                   help="Print the converted Markdown on stdout (with --json: as a "
                        "'content' field per file). Without --output no vault is kept "
                        "and image extraction, originals and MOC are disabled.")
    g.add_argument("--dry-run", action="store_true",
                   help="Only scan and list what would be converted; write nothing")
    g.add_argument("--check", action="store_true",
                   help="Report OCR (Tesseract + languages), LibreOffice and local "
                        "LLM availability, then exit")
    g.add_argument("--quiet", "-q", action="store_true", help="Only errors on stderr")
    g.add_argument("--verbose", "-v", action="store_true", help="Log every file on stderr")
    return p


# ---------------------------------------------------------------------- #
#  Option layering
# ---------------------------------------------------------------------- #

def resolve_options(args: argparse.Namespace) -> tuple[dict, list[str]]:
    """Merge defaults < app settings < --config < explicit flags.

    Returns (options, notes) — notes describe where settings came from.
    """
    from app.core.settings import load_app_settings, load_settings_file, settings_to_options

    opts = dict(DEFAULTS)
    notes: list[str] = []
    explicit_inputs = bool(args.inputs or args.source)

    if args.app_settings:
        raw = load_app_settings()
        if raw is None:
            raise ValueError("--app-settings: no saved settings of the AllTOMd "
                             "desktop app were found on this machine")
        layer = settings_to_options(raw, include_paths=True)
        if explicit_inputs:
            layer.pop("source", None)
        opts.update(layer)
        notes.append("app settings")

    if args.config:
        if not args.config.exists():
            raise ValueError(f"--config file does not exist: {args.config}")
        layer = settings_to_options(load_settings_file(args.config), include_paths=True)
        if explicit_inputs:
            layer.pop("source", None)
        opts.update(layer)
        notes.append(f"config {args.config}")

    for key in DEFAULTS:
        val = getattr(args, key, None)
        if val is not None:
            opts[key] = val

    if args.attr:
        attrs = dict(opts.get("attrs") or {})
        for kv in args.attr:
            if "=" not in kv:
                raise ValueError(f"--attr expects KEY=VALUE, got: {kv}")
            k, v = kv.split("=", 1)
            if k.strip():
                attrs[k.strip()] = v.strip()
        opts["attrs"] = attrs

    # Never take the key from argv if the env var is set (keeps it out of ps).
    env_key = os.environ.get("ALLTOMD_AI_KEY")
    if env_key:
        opts["ai_key"] = env_key

    for key in ("output", "base_dir", "template_dir"):
        if opts.get(key) is not None and not isinstance(opts[key], Path):
            opts[key] = Path(opts[key])
    return opts, notes


def resolve_ai(opts: dict) -> dict:
    """Decide which LLM backend to use, probing local servers when relevant.

    Returns a status dict: status = off | enabled | skipped, plus preset,
    endpoint, model, reason. "skipped" means AI was requested but no usable
    backend was found — conversion continues without tags/summaries.
    """
    from app.utils.llm import AI_PRESETS, detect_local_llm, list_models, pick_chat_model

    if not (opts["ai_auto_tags"] or opts["ai_auto_summary"]):
        return {"status": "off"}

    preset = opts["ai_preset"] or ("custom" if opts["ai_endpoint"] else "auto")
    model = opts["ai_model"]
    key = opts["ai_key"]

    def skipped(reason: str, **extra) -> dict:
        return {"status": "skipped", "preset": preset, "reason": reason, **extra}

    def enabled(endpoint: str, mdl: str, **extra) -> dict:
        return {"status": "enabled", "preset": preset, "endpoint": endpoint,
                "model": mdl, **extra}

    def preferred(models: list[str]) -> str:
        # Ollama lists "llama3:latest" for "llama3"
        if model and f"{model}:latest" in models:
            return f"{model}:latest"
        return model

    if preset == "auto":
        found = detect_local_llm(preferred_model=model)
        if not found:
            return skipped("no local LLM server answered (Ollama on :11434, "
                           "LM Studio on :1234)")
        mdl = pick_chat_model(found["models"], preferred(found["models"]))
        return enabled(found["endpoint"], mdl, detected=found["preset"])

    if preset in ("ollama", "lmstudio"):
        endpoint = opts["ai_endpoint"] or AI_PRESETS[preset]["endpoint"]
        try:
            models = list_models(endpoint, key, timeout_s=2.0)
        except RuntimeError as e:
            return skipped(f"{preset} server not reachable at {endpoint}: {e}")
        if not models:
            return skipped(f"{preset} at {endpoint} has no models loaded")
        return enabled(endpoint, pick_chat_model(models, preferred(models)))

    if preset == "openai":
        if not key:
            return skipped("openai preset needs an API key (ALLTOMD_AI_KEY)")
        endpoint = opts["ai_endpoint"] or AI_PRESETS["openai"]["endpoint"]
        return enabled(endpoint, model or AI_PRESETS["openai"]["model"])

    # custom
    endpoint = opts["ai_endpoint"]
    if not endpoint:
        return skipped("custom preset needs --ai-endpoint")
    try:
        models = list_models(endpoint, key, timeout_s=3.0)
    except RuntimeError as e:
        if str(e).startswith("unreachable"):
            return skipped(f"endpoint not reachable: {endpoint} ({e})")
        models = []  # server up but no /models route — trust the given model
    if not model:
        if not models:
            return skipped("no --ai-model given and the endpoint does not list models")
        model = pick_chat_model(models)
    return enabled(endpoint, model)


# ---------------------------------------------------------------------- #
#  Main
# ---------------------------------------------------------------------- #

def main(argv: list[str] | None = None) -> None:
    # ProcessPoolExecutor workers (Office XML conversion) need this on
    # Windows "spawn" and frozen builds.
    from app.core.xml_workers import freeze_support
    freeze_support()

    # Markdown is UTF-8; don't let a cp1250 console mangle stdout.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = build_parser()
    args = parser.parse_args(argv)
    machine = args.json or args.stdout

    def say(msg: str) -> None:
        """Human progress: stdout normally, stderr when stdout carries data."""
        if args.quiet:
            return
        print(msg, file=sys.stderr if machine else sys.stdout, flush=True)

    def fail(msg: str, code: int = EXIT_USAGE) -> None:
        if args.json:
            print(json.dumps({"status": "error", "error": msg}, ensure_ascii=False))
        print(f"Error: {msg}", file=sys.stderr)
        sys.exit(code)

    try:
        opts, setting_notes = resolve_options(args)
    except (ValueError, OSError, json.JSONDecodeError) as e:
        fail(str(e))

    # ------------------------------------------------------------------
    # --check: environment report
    # ------------------------------------------------------------------
    if args.check:
        from app.core.capabilities import collect
        caps = collect(opts["tesseract"])
        caps["version"] = _version()
        if args.json:
            print(json.dumps(caps, ensure_ascii=False, indent=2))
        else:
            ocr = caps["ocr"]
            print(f"AllTOMd {caps['version']}")
            print(f"OCR (Tesseract): {'OK ' + str(ocr['version']) if ocr['available'] else 'NOT FOUND'}"
                  + (f" — {ocr['path']}" if ocr["path"] else ""))
            if ocr["languages"]:
                print(f"  languages: {', '.join(ocr['languages'])}")
            lo = caps["libreoffice"]
            print(f"LibreOffice (.doc/.xls/.odt/.ods/.odp): "
                  f"{'OK — ' + lo['path'] if lo['available'] else 'NOT FOUND'}")
            for srv in caps["ai"]["local_servers"]:
                state = (f"running, models: {', '.join(srv['models']) or '(none)'}"
                         if srv["running"] else "not running")
                print(f"Local LLM {srv['preset']} ({srv['endpoint']}): {state}")
            print("Formats: " + "; ".join(f"{k}: {', '.join(v)}"
                                          for k, v in caps["formats"].items()))
        sys.exit(EXIT_OK)

    # ------------------------------------------------------------------
    # Inputs
    # ------------------------------------------------------------------
    if args.status:
        args.sync = args.inbox = args.dry_run = True
    if args.sync:
        args.prune = True
        if args.update_mode is None:
            opts["update_mode"] = "changed_only"

    raw_inputs = list(args.inputs or [])
    if opts.get("source") and not (args.into or args.replace):
        raw_inputs.insert(0, str(opts["source"]))
    if not raw_inputs and not args.inbox:
        parser.print_usage(sys.stderr)
        fail("no input given — pass files/folders/patterns (or --source, or --inbox)")
    if (args.into or args.replace) and args.prune:
        fail("--prune/--sync work on a source folder; don't combine them with --into/--replace")
    if args.into and args.replace:
        fail("use either --into or --replace, not both")

    output: Path | None = opts["output"]
    vault_ops = args.prune or args.inbox or args.into or args.replace
    if vault_ops and output is None:
        fail("--sync/--prune/--inbox/--into/--replace need --output (the vault)")
    temp_output = False
    if output is None:
        if args.stdout:
            output = Path(tempfile.mkdtemp(prefix="alltomd-"))
            temp_output = True
            # Nothing written there survives, so don't produce links to it.
            opts.update(extract_images=False, copy_originals=False, moc=False)
        elif not args.dry_run:
            fail("--output is required (or use --stdout / --dry-run)")

    if opts["template_dir"] and not opts["template_dir"].exists():
        fail(f"template directory does not exist: {opts['template_dir']}")

    from app.core.batch import (
        InputError, Selection, collect_items, expand_inputs, parse_extensions,
    )
    from app.models.file_item import DrawingMode

    selection = Selection(
        include=list(opts["include"] or []),
        exclude=list(opts["exclude"] or []),
        extensions=parse_extensions(opts["ext"] or []),
    )

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    log_dir = _default_log_dir()
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "alltomd.log", encoding="utf-8",
            maxBytes=2 * 1024 * 1024, backupCount=5,
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        root_logger.addHandler(file_handler)
    except OSError:
        pass  # read-only cwd — keep going without a log file

    stream_handler = logging.StreamHandler(sys.stderr)
    if args.quiet:
        stream_level = logging.ERROR
    elif args.verbose or not machine:
        stream_level = logging.INFO
    else:
        stream_level = logging.WARNING
    stream_handler.setLevel(stream_level)
    stream_handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    root_logger.addHandler(stream_handler)

    if setting_notes:
        say(f"Settings from: {', '.join(setting_notes)}")

    # ------------------------------------------------------------------
    # Scan
    # ------------------------------------------------------------------
    from app.core import vault as vault_mod

    items: list = []
    base_dir: Path = output.resolve() if output else Path.cwd()
    try:
        if raw_inputs:
            inputs = expand_inputs(raw_inputs)
            exclude_dirs = {output.resolve()} if output and not temp_output else set()
            items, base_dir = collect_items(
                inputs,
                base_dir=opts["base_dir"],
                selection=selection,
                exclude_dirs=exclude_dirs,
                drawing_mode=DrawingMode(opts["drawing_mode"]),
                on_progress=None,
                is_cancelled=lambda: _cancelled,
            )
    except InputError as e:
        fail(str(e))

    # Files from outside the source folder → explicit place in the vault.
    if args.replace:
        if len(items) != 1:
            fail(f"--replace takes exactly one input file (got {len(items)})")
        note = Path(args.replace)
        if note.is_absolute():
            try:
                note = note.resolve().relative_to(output.resolve())
            except ValueError:
                fail(f"--replace note is not inside the vault {output}")
        if note.suffix.lower() != ".md":
            note = note.with_suffix(".md")
        if not (output / note).exists():
            print(f"Warning: {note.as_posix()} does not exist yet — it will be created",
                  file=sys.stderr)
        items[0].vault_rel = note.with_suffix(items[0].source_path.suffix)
        items[0].origin = "external"
    elif args.into:
        into = Path(args.into)
        if into.is_absolute() or ".." in into.parts:
            fail("--into must be a folder path relative to the vault")
        for it in items:
            it.vault_rel = into / it.source_path.relative_to(base_dir)
            it.origin = "external"

    if args.inbox:
        inbox = vault_mod.inbox_items(output)
        for it in inbox:
            it.drawing_mode = DrawingMode(opts["drawing_mode"])
        items += inbox
        if not raw_inputs:
            base_dir = output.resolve()

    def md_path_for(item) -> Path | None:
        if output is None or temp_output:
            return None
        return output / vault_mod.note_rel_for(item, base_dir)

    sync_counts: dict[str, int] = {}
    if output is not None and not temp_output and output.exists():
        sync_counts = vault_mod.annotate_sync_status(
            items, base_dir, output, override_manual=args.override_manual)
    orphans = (vault_mod.find_orphans(output, base_dir)
               if args.prune and raw_inputs and output.exists() else [])

    # ------------------------------------------------------------------
    # --dry-run: plan only
    # ------------------------------------------------------------------
    if args.dry_run:
        by_type: dict[str, int] = {}
        files = []
        for it in items:
            by_type[it.file_type.value] = by_type.get(it.file_type.value, 0) + 1
            out = md_path_for(it)
            files.append({
                "source": str(it.source_path),
                "output": str(out) if out else None,
                "origin": it.origin,
                "sync_status": it.sync_status or None,
                "file_type": it.file_type.value,
                "supported": it.supported,
                "pages": it.page_count,
                "large_format": it.is_large_format,
                "size_bytes": it.size_bytes,
                "note": it.error or None,
            })
        if args.json:
            print(json.dumps({
                "status": "dry_run", "base_dir": str(base_dir),
                "output": str(output) if output else None,
                "total": len(items), "by_type": by_type,
                "by_sync_status": sync_counts,
                "to_remove": [o.to_dict() for o in orphans],
                "files": files,
            }, ensure_ascii=False, indent=2))
        else:
            print(f"Base dir: {base_dir}")
            for f in files:
                tag = f["sync_status"] or f["file_type"]
                print(f"  [{tag}] {f['source']}"
                      + (f"  -> {f['output']}" if f["output"] else "")
                      + (f"  ({f['note']})" if f["note"] else ""))
            for o in orphans:
                print(f"  [to remove] {o.note_rel}  (source gone: {o.source})")
            print(f"{len(items)} file(s): "
                  + ", ".join(f"{k}={v}" for k, v in sorted(by_type.items())))
            if sync_counts:
                print("Sync: " + ", ".join(f"{k}={v}" for k, v in sorted(sync_counts.items()))
                      + (f", to remove={len(orphans)}" if args.prune else ""))
        sys.exit(EXIT_OK)

    # ------------------------------------------------------------------
    # AI backend
    # ------------------------------------------------------------------
    ai = resolve_ai(opts)
    if ai["status"] == "skipped":
        if opts["ai_required"]:
            fail(f"AI requested but unavailable: {ai['reason']}", EXIT_AI_UNAVAILABLE)
        print(f"Warning: AI tags/summary skipped — {ai['reason']}", file=sys.stderr)
    elif ai["status"] == "enabled":
        say(f"AI: {ai['preset']}"
            + (f" → {ai['detected']}" if ai.get("detected") else "")
            + f" ({ai['endpoint']}, model {ai['model']})")

    # ------------------------------------------------------------------
    # Tesseract
    # ------------------------------------------------------------------
    from app.utils.ocr_engine import find_tesseract
    tesseract_cmd = find_tesseract(opts["tesseract"])
    from app.models.file_item import FileType
    needs_ocr = any(it.file_type in (FileType.PDF_SCAN, FileType.IMAGE, FileType.HEIC)
                    for it in items)
    missing_langs: list[str] = []
    if not needs_ocr:
        pass
    elif not tesseract_cmd:
        print("Warning: Tesseract OCR not found — scanned PDFs and images will be "
              "marked as OCR errors. Run `alltomd --check` for details.",
              file=sys.stderr)
    else:
        from app.core.capabilities import check_ocr
        installed = set(check_ocr(tesseract_cmd)["languages"])
        if installed:
            missing_langs = [l for l in opts["ocr_lang"].split("+")
                             if l and l not in installed]
        if missing_langs:
            print(f"Warning: OCR language(s) not installed in Tesseract: "
                  f"{', '.join(missing_langs)} (installed: {', '.join(sorted(installed))}). "
                  f"OCR of scans/images will fail — pass e.g. --ocr-lang "
                  f"{'+'.join(sorted(installed - {'osd'})) or 'eng'}.",
                  file=sys.stderr)

    # ------------------------------------------------------------------
    # Prune (before converting, so MOC indexes reflect the removal)
    # ------------------------------------------------------------------
    pruned: list[dict] = []
    if orphans:
        pruned = vault_mod.prune(output, orphans, hard_delete=args.hard_delete)
        say(f"Removed {len(pruned)} note(s) whose source was deleted"
            + ("" if args.hard_delete else " → .trash/"))

    if not items and not pruned:
        say("No supported files found.")
        if args.json:
            print(json.dumps({"status": "ok", "base_dir": str(base_dir),
                              "output": None if temp_output else str(output),
                              "counts": {"total": 0}, "pruned": [], "files": []}, indent=2))
        sys.exit(EXIT_OK)

    say(f"Found {len(items)} file(s) under {base_dir}. Converting…")

    # ------------------------------------------------------------------
    # Convert (pure Python — no PyQt6)
    # ------------------------------------------------------------------
    from app.core.pipeline import ConversionPipeline

    user_tags = [t.strip() for t in str(opts["tags"]).split(",") if t.strip()]
    output.mkdir(parents=True, exist_ok=True)

    def _log(msg: str, level: str):
        log_level = {"warn": logging.WARNING}.get(level, getattr(logging, level.upper(), logging.INFO))
        logging.getLogger().log(log_level, msg)

    def _progress(cur: int, tot: int, name: str):
        # Per-file lines would flood an agent's context — only with --verbose.
        if not args.quiet and (not machine or args.verbose):
            print(f"[{cur}/{tot}] {name}", file=sys.stderr if machine else sys.stdout,
                  flush=True)

    ai_on = ai["status"] == "enabled"
    started = time.time()
    pipeline = ConversionPipeline(
        items=items,
        source_dir=base_dir,
        output_dir=output,
        ocr_lang=opts["ocr_lang"],
        copy_originals=opts["copy_originals"],
        update_mode=opts["update_mode"],
        tesseract_cmd=tesseract_cmd,
        extract_images=opts["extract_images"],
        embed_images_inline=opts["embed_images_inline"],
        process_pool_xml=opts["process_pool_xml"],
        ocr_max_side=opts["ocr_max_side"],
        ocr_psm=opts["ocr_psm"],
        user_tags=user_tags,
        custom_attrs=opts["attrs"],
        dpi=opts["dpi"],
        ai_endpoint=ai.get("endpoint", "") if ai_on else "",
        ai_key=opts["ai_key"],
        ai_model=ai.get("model", "") if ai_on else "",
        ai_auto_tags=opts["ai_auto_tags"] and ai_on,
        ai_auto_summary=opts["ai_auto_summary"] and ai_on,
        ai_tag_mode=opts["ai_tag_mode"],
        ai_max_chars=opts["ai_max_chars"],
        generate_moc=opts["moc"],
        folder_tags_enabled=opts["folder_tags"],
        folder_tags_depth=opts["folder_tags_depth"],
        title_dot_replacement=opts["title_dot_replacement"],
        template_dir=opts["template_dir"],
        track=not temp_output,
        override_manual=args.override_manual,
        on_progress=_progress,
        on_log=_log,
        is_cancelled=lambda: _cancelled,
    )

    result = pipeline.execute()
    elapsed = round(time.time() - started, 2)

    files = result.get("files", [])
    if args.stdout:
        for f in files:
            out = f.get("output")
            f["content"] = (Path(out).read_text(encoding="utf-8")
                            if out and Path(out).exists() else None)
    if temp_output:
        for f in files:
            f["output"] = None

    status_counts: dict[str, int] = {}
    for f in files:
        status_counts[f["status"]] = status_counts.get(f["status"], 0) + 1

    if args.json:
        report = {
            "status": "interrupted" if _cancelled else
                      ("partial" if result["errors"] else "ok"),
            "version": _version(),
            "base_dir": str(base_dir),
            "output": None if temp_output else str(output),
            "report": None if temp_output else str(output / "_conversion_report.md"),
            "elapsed_s": elapsed,
            "settings_from": setting_notes,
            "ocr": {"tesseract": tesseract_cmd, "lang": opts["ocr_lang"],
                    "missing_languages": missing_langs},
            "ai": ai,
            "counts": {
                "total": len(items),
                "ok": result["ok"],
                "skipped": result["skipped"],
                "errors": len(result["errors"]),
                "by_status": status_counts,
                "removed": len(pruned),
            },
            "pruned": pruned,
            "files": files,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.stdout:
        for f in files:
            if f.get("content") is None:
                continue
            print(f"<!-- alltomd:file source=\"{f['source']}\" status=\"{f['status']}\" -->")
            print(f["content"].rstrip("\n"))
            print()

    if temp_output:
        shutil.rmtree(output, ignore_errors=True)

    say(f"\nDone in {elapsed}s. OK: {result['ok']}, skipped: {result['skipped']}, "
        f"errors: {len(result['errors'])}"
        + ("" if temp_output else f" — vault: {output}"))

    if _cancelled:
        print("Interrupted by user (SIGINT)", file=sys.stderr)
        sys.exit(EXIT_INTERRUPTED)
    if result["errors"]:
        for name, err in result["errors"]:
            print(f"  ✗ {name}: {err}", file=sys.stderr)
        sys.exit(EXIT_FILE_ERRORS)
    sys.exit(EXIT_OK)


if __name__ == "__main__":
    main()
