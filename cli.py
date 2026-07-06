"""AllTOMd CLI – convert document folders to an Obsidian vault without a GUI.

Usage:
    python cli.py --source ./docs --output ./vault
    python cli.py --source ./docs --output ./vault --ocr-lang eng --copy-originals
    python cli.py --source ./docs --output ./vault --moc --folder-tags --tags "tag1,tag2"
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path


def main() -> None:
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

    # Behaviour
    p.add_argument("--copy-originals", action="store_true",
                   help="Copy source files into _attachments/")
    p.add_argument("--update-mode", default="overwrite",
                   choices=["overwrite", "changed_only", "skip"],
                   help="How to handle existing .md files (default: overwrite)")

    # Tags & organisation
    p.add_argument("--tags", default="",
                   help="Comma-separated list of tags applied to every file")
    p.add_argument("--moc", action="store_true",
                   help="Generate Map of Content (_index.md) notes per folder")
    p.add_argument("--folder-tags", action="store_true",
                   help="Derive tags from folder hierarchy")
    p.add_argument("--folder-tags-depth", type=int, default=1,
                   help="How many folder levels to use for folder tags (default: 1)")

    # Template system
    p.add_argument("--template-dir", type=Path, default=None,
                   help="Path to a directory with custom {{placeholder}} templates")

    # AI / LLM
    p.add_argument("--ai-endpoint", default="",
                   help="OpenAI-compatible API endpoint for AI features")
    p.add_argument("--ai-key", default="",
                   help="API key for the AI endpoint")
    p.add_argument("--ai-model", default="",
                   help="Model name for the AI endpoint")

    args = p.parse_args()

    # ------------------------------------------------------------------
    # Validate inputs early
    # ------------------------------------------------------------------
    if not args.source.exists():
        print(f"Error: source path does not exist: {args.source}", file=sys.stderr)
        sys.exit(1)

    if args.template_dir and not args.template_dir.exists():
        print(f"Error: template directory does not exist: {args.template_dir}",
              file=sys.stderr)
        sys.exit(1)

    # ------------------------------------------------------------------
    # Logging (mirrors main.py but writes to a separate file)
    # ------------------------------------------------------------------
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler("alltomd-cli.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )

    # ------------------------------------------------------------------
    # QCoreApplication – required for QThread signal/slot machinery
    # even when running synchronously.
    # ------------------------------------------------------------------
    from PyQt6.QtCore import QCoreApplication

    _app = QCoreApplication(sys.argv)

    # ------------------------------------------------------------------
    # Scan
    # ------------------------------------------------------------------
    from app.workers.scanner import ScannerThread

    scanner = ScannerThread(args.source)
    items: list = []

    def _on_scan_finished(result: list) -> None:
        nonlocal items
        items = result

    scanner.finished.connect(_on_scan_finished)
    scanner.run()  # synchronous call – runs in the current thread

    if not items:
        print("No supported files found.")
        sys.exit(0)

    print(f"Found {len(items)} file(s). Converting…")

    # ------------------------------------------------------------------
    # Convert
    # ------------------------------------------------------------------
    from app.workers.converter import ConverterThread

    # Parse comma-separated tags
    user_tags = [t.strip() for t in args.tags.split(",") if t.strip()]

    # Ensure the output directory exists
    args.output.mkdir(parents=True, exist_ok=True)

    converter = ConverterThread(
        items=items,
        source_dir=args.source,
        output_dir=args.output,
        ocr_lang=args.ocr_lang,
        copy_originals=args.copy_originals,
        update_mode=args.update_mode,
        tesseract_cmd=None,  # auto-detect (bundled, PATH, or typical locations)
        user_tags=user_tags,
        ai_endpoint=args.ai_endpoint,
        ai_key=args.ai_key,
        ai_model=args.ai_model,
        generate_moc=args.moc,
        folder_tags_enabled=args.folder_tags,
        folder_tags_depth=args.folder_tags_depth,
        template_dir=args.template_dir,
    )
    converter.log.connect(lambda msg, level: print(f"[{level}] {msg}"))
    converter.run()  # synchronous call – signals are dispatched immediately

    print("Done.")


if __name__ == "__main__":
    main()
