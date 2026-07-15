# Faza 3 – Implementation Plan

**Goal:** Watch mode, CLI, settings export/import, full-text search.

**Architecture:** New WatchWorker (QThread + watchdog), CLI entry point (argparse + QCoreApplication), search tab with grep backend.

## Global Constraints
- Python 3.14+, PyQt6, watchdog (new dep), argparse (stdlib)
- CLI uses same ScannerThread + ConverterThread as GUI
- Search uses grep subprocess with fallback to Python rglob

---

### Task 1: Watch mode

**Files:**
- Create: `app/workers/watch_worker.py`
- Modify: `app/tabs/setup_tab.py` — watch checkbox
- Modify: `app/main_window.py` — start/stop watch
- Modify: `requirements.txt` — add `watchdog`

`WatchWorker(QThread)`:
```python
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class WatchHandler(FileSystemEventHandler):
    def __init__(self, callback):
        self.callback = callback
    def on_created(self, event): self.callback(event.src_path)
    def on_modified(self, event): self.callback(event.src_path)

class WatchWorker(QThread):
    file_detected = pyqtSignal(str)  # path
    
    def __init__(self, source_dir):
        super().__init__()
        self.source_dir = source_dir
        self._observer = None
    
    def run(self):
        self._observer = Observer()
        handler = WatchHandler(lambda p: self.file_detected.emit(p))
        self._observer.schedule(handler, str(self.source_dir), recursive=True)
        self._observer.start()
        self._observer.join()  # blocks until stop
    
    def stop(self):
        if self._observer:
            self._observer.stop()
            self._observer.join()
```

UI: checkbox "Monitoruj folder źródłowy (watch mode)" in SetupTab. MainWindow connects signal: on file detected → classify single file → add to list → if auto-convert enabled, convert.

Commit: `feat: add watch mode with watchdog for auto-detection of new files`

### Task 2: CLI mode

**Files:**
- Create: `cli.py`

```python
"""AllTOMd CLI – convert documents without GUI."""
import argparse, sys
from pathlib import Path

def main():
    p = argparse.ArgumentParser(prog="alltomd", description="Convert documents to Obsidian vault")
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--ocr-lang", default="pol+eng")
    p.add_argument("--copy-originals", action="store_true")
    p.add_argument("--no-gui", action="store_true", default=True)
    p.add_argument("--update-mode", default="overwrite", choices=["overwrite","changed_only","skip"])
    p.add_argument("--tags", default="")
    p.add_argument("--moc", action="store_true")
    p.add_argument("--folder-tags", action="store_true")
    p.add_argument("--folder-tags-depth", type=int, default=1)
    p.add_argument("--template-dir", type=Path)
    p.add_argument("--ai-endpoint", default="")
    p.add_argument("--ai-key", default="")
    p.add_argument("--ai-model", default="")
    args = p.parse_args()

    from PyQt6.QtCore import QCoreApplication
    app = QCoreApplication(sys.argv)  # needed for QThread

    from app.workers.scanner import ScannerThread
    from app.workers.converter import ConverterThread
    import time

    # Scan
    scanner = ScannerThread(args.source)
    items = []
    def on_finished(result): nonlocal items; items = result
    scanner.finished.connect(on_finished)
    scanner.run()  # synchronous in CLI

    if not items:
        print("No files found.")
        sys.exit(1)

    print(f"Found {len(items)} files. Converting...")

    # Convert
    converter = ConverterThread(
        items=items, source_dir=args.source, output_dir=args.output,
        ocr_lang=args.ocr_lang, copy_originals=args.copy_originals,
        update_mode=args.update_mode, tesseract_cmd=None,
        user_tags=[t.strip() for t in args.tags.split(",") if t.strip()],
        ai_endpoint=args.ai_endpoint, ai_key=args.ai_key, ai_model=args.ai_model,
        generate_moc=args.moc, folder_tags_enabled=args.folder_tags,
        folder_tags_depth=args.folder_tags_depth,
        template_dir=args.template_dir,
    )
    converter.log.connect(lambda msg, level: print(f"[{level}] {msg}"))
    converter.finished.connect(lambda: app.quit())
    converter.run()  # synchronous in CLI
    app.exec()

    print("Done.")

if __name__ == "__main__":
    main()
```

Commit: `feat: add CLI mode for scripted/cron conversions`

### Task 3: Export/import settings

**Files:**
- Modify: `app/tabs/setup_tab.py` — two buttons + handlers

Buttons in SetupTab (below scan/cancel): "Zapisz konfigurację…" / "Wczytaj konfigurację…"

Export: collect all QSettings keys → JSON → QFileDialog save
Import: QFileDialog open → JSON → validate keys → confirm dialog → write to QSettings → reload UI

Commit: `feat: add settings export/import (JSON)`

### Task 4: Full-text search

**Files:**
- Create: `app/tabs/search_tab.py`
- Modify: `app/ui/ribbon.py` — add "Szukaj" tab
- Modify: `app/main_window.py` — add search tab to stack

`SearchTab(QWidget)`:
- QLineEdit for query
- QPushButton "Szukaj"
- QTextEdit (read-only) for results
- Logic: `subprocess.run(["grep", "-rnl", query, str(output_dir)])` — fallback to Python `rglob` + `read_text` + `find`

Ribbon: add new icon/tab for search (index 3).

Commit: `feat: add full-text search tab with grep backend`
