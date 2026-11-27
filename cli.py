"""AllTOMd CLI – convert document folders to an Obsidian vault without a GUI.

Usage:
    python cli.py --source ./docs --output ./vault
    python cli.py --source ./docs --output ./vault --ocr-lang eng --copy-originals
    python cli.py --source ./docs --output ./vault --moc --folder-tags --tags "tag1,tag2"
"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Global flag for graceful shutdown on SIGINT
_cancelled = False


def _handle_sigint(signum, frame):
    global _cancelled
    _cancelled = True
    print("\nInterrupted — finishing current files…", file=sys.stderr)


signal.signal(signal.SIGINT, _handle_sigint)

# Deferred imports to avoid heavy deps at parse-arg time
# check_tesseract is imported lazily in main()


def main() -> None:
    # ProcessPoolExecutor workers (Office XML conversion) need this on
    # Windows "spawn" and frozen builds.
    from app.core.xml_workers import freeze_support
    freeze_support()

    p = argparse.ArgumentParser(
        prog="alltomd",
        description="Convert documents to an Obsidian vault",
    )

    # Required
    p.add_argument("--source", required=True, type=Path,
                   help="Source directory (or file) to convert")
    p.add_argument("--output", required=True, type=Path,
                   help="Output vault directory")

    # OCR
    p.add_argument("--ocr-lang", default="pol+eng",
                   help="OCR language(s) (default: pol+eng)")
    p.add_argument("--dpi", type=int, default=300,
                   help="DPI for image/pdf rendering (default: 300)")
    p.add_argument("--ocr-max-side", type=int, default=4000,
                   help="Downscale images/tiles so the longest side is at most "
                        "this many pixels before OCR (0 = no limit, default: 4000)")
    p.add_argument("--ocr-psm", type=int, default=0,
                   help="Tesseract page-segmentation mode (--psm); 0 = Tesseract default")

    # Behaviour
    p.add_argument("--copy-originals", action="store_true",
                   help="Copy source files into _attachments/")
    p.add_argument("--no-extract-images", dest="extract_images", action="store_false",
                   help="Disable detection and inline placement of embedded images "
                        "from DOCX/PPTX/PDF (enabled by default)")
    p.add_argument("--no-inline-images", dest="embed_images_inline", action="store_false",
                   help="Extract embedded images but collect them in a trailing "
                        "'Osadzone obrazy' section instead of placing them inline "
                        "at their original position (enabled by default)")
    p.add_argument("--process-pool-xml", dest="process_pool_xml", action="store_true",
                   help="Convert DOCX/XLSX/PPTX in a process pool instead of threads "
                        "(bypasses the GIL for large files)")
    p.add_argument("--update-mode", default="overwrite",
                   choices=["overwrite", "changed_only", "skip"],
                   help="How to handle existing .md files (default: overwrite)")
    p.add_argument("--quiet", action="store_true",
                   help="Suppress progress messages, only errors")

    # Tags & organisation
    p.add_argument("--tags", default="",
                   help="Comma-separated list of tags applied to every file")
    p.add_argument("--moc", action="store_true",
                   help="Generate Map of Content (_index.md) notes per folder")
    p.add_argument("--folder-tags", action="store_true",
                   help="Derive tags from folder hierarchy")
    p.add_argument("--folder-tags-depth", type=int, default=1,
                   help="How many folder levels to use for folder tags (default: 1)")
    p.add_argument("--title-dot-replacement", default="",
                   help="Replace dots in note titles with this string (e.g. '_'). "
                        "Only affects the title, never the file extension. "
                        "Disabled by default.")

    # Template system
    p.add_argument("--template-dir", type=Path, default=None,
                   help="Path to a directory with custom {{placeholder}} templates")

    # AI / LLM
    p.add_argument("--ai-endpoint", default="",
                   help="OpenAI-compatible API endpoint for AI features")
    p.add_argument("--ai-key", default="",
                   help="API key for the AI endpoint (prefer ALLTOMD_AI_KEY env var)")
    p.add_argument("--ai-model", default="",
                   help="Model name for the AI endpoint")
    p.add_argument("--ai-auto-tags", action="store_true",
                   help="Auto-generate tags using the AI endpoint")
    p.add_argument("--ai-auto-summary", action="store_true",
                   help="Auto-generate summaries using the AI endpoint")
    p.add_argument("--ai-tag-mode", default="free",
                   choices=["free", "restrict", "extend"],
                   help="How AI uses --tags: free (always applied + AI adds its own), "
                        "restrict (AI picks only from --tags), "
                        "extend (AI picks from --tags and may add new ones)")

    args = p.parse_args()

    # Resolve AI key: env var takes priority over CLI flag (no key in ps/argv)
    ai_key = os.environ.get("ALLTOMD_AI_KEY", args.ai_key)

    # ------------------------------------------------------------------
    # Validate inputs
    # ------------------------------------------------------------------
    if not args.source.exists():
        print(f"Error: source path does not exist: {args.source}", file=sys.stderr)
        sys.exit(1)

    if args.template_dir and not args.template_dir.exists():
        print(f"Error: template directory does not exist: {args.template_dir}",
              file=sys.stderr)
        sys.exit(1)

    # ------------------------------------------------------------------
    # Tesseract check
    # ------------------------------------------------------------------
    from app.utils.ocr_engine import find_tesseract
    tesseract_cmd = find_tesseract()
    if not tesseract_cmd:
        print("Warning: Tesseract OCR not found — scanned/image PDFs will be "
              "marked as OCR errors in the report. Install tesseract-ocr for OCR support.",
              file=sys.stderr)

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    log_dir = Path(os.environ.get("ALLTOMD_LOG_DIR", os.getcwd()))
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "alltomd.log"

    file_handler = RotatingFileHandler(
        log_file, encoding="utf-8", maxBytes=2 * 1024 * 1024, backupCount=5
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.WARNING if args.quiet else logging.INFO)
    stream_handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))

    # Root logger — used by app.core.pipeline (logger.info)
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()
    root_logger.addHandler(file_handler)
    root_logger.addHandler(stream_handler)

    # ------------------------------------------------------------------
    # Scan (pure Python — no PyQt6)
    # ------------------------------------------------------------------
    from app.core.scan import scan_directory, classify_file

    if args.source.is_file():
        item = classify_file(args.source)
        items = [item] if item else []
    else:
        def _progress(msg: str):
            if not args.quiet:
                print(msg)

        items = scan_directory(args.source, on_progress=_progress)

    if not items:
        print("No supported files found.")
        sys.exit(0)

    if not args.quiet:
        print(f"Found {len(items)} file(s). Converting…")

    # ------------------------------------------------------------------
    # Convert (pure Python — no PyQt6)
    # ------------------------------------------------------------------
    from app.core.pipeline import ConversionPipeline

    user_tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    args.output.mkdir(parents=True, exist_ok=True)

    def _log(msg: str, level: str):
        # Forward to root logger — handlers (file + stream) control destination
        log_level = getattr(logging, level.upper(), logging.INFO)
        logging.getLogger().log(log_level, msg)

    pipeline = ConversionPipeline(
        items=items,
        source_dir=args.source if args.source.is_dir() else args.source.parent,
        output_dir=args.output,
        ocr_lang=args.ocr_lang,
        copy_originals=args.copy_originals,
        update_mode=args.update_mode,
        tesseract_cmd=tesseract_cmd,
        extract_images=args.extract_images,
        embed_images_inline=args.embed_images_inline,
        process_pool_xml=args.process_pool_xml,
        ocr_max_side=args.ocr_max_side,
        ocr_psm=args.ocr_psm,
        user_tags=user_tags,
        dpi=args.dpi,
        ai_endpoint=args.ai_endpoint,
        ai_key=ai_key,
        ai_model=args.ai_model,
        ai_auto_tags=args.ai_auto_tags,
        ai_auto_summary=args.ai_auto_summary,
        ai_tag_mode=args.ai_tag_mode,
        generate_moc=args.moc,
        folder_tags_enabled=args.folder_tags,
        folder_tags_depth=args.folder_tags_depth,
        title_dot_replacement=args.title_dot_replacement,
        template_dir=args.template_dir,
        on_progress=lambda cur, tot, name: (
            print(f"[{cur}/{tot}] {name}") if not args.quiet else None
        ),
        on_log=_log,
        is_cancelled=lambda: _cancelled,
    )

    result = pipeline.execute()

    if not args.quiet:
        print(f"\nDone. OK: {result['ok']}, skipped: {result['skipped']}, "
              f"errors: {len(result['errors'])}")

    if _cancelled:
        print("Interrupted by user (SIGINT)", file=sys.stderr)
        sys.exit(130)

    if result["errors"]:
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
