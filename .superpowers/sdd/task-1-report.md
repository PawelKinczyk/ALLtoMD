# Task 1 Report: Watch mode (watchdog)

**Status:** Complete

## Deliverables

| File | Action |
|------|--------|
| `app/workers/watch_worker.py` | Created |
| `app/workers/scanner.py` | Refactored — extracted `classify_file()` as standalone function |
| `app/tabs/setup_tab.py` | Modified — added watch mode checkbox + auto-convert checkbox |
| `app/tabs/progress_tab.py` | Modified — added `add_item()` for incremental tree population |
| `app/main_window.py` | Modified — wired watch toggle, file detection handler, auto-convert |
| `requirements.txt` | Modified — added `watchdog>=4.0.0` |

## Implementation Details

### WatchWorker (`app/workers/watch_worker.py`)
A `QThread` subclass that wraps `watchdog.observers.Observer`. It monitors the configured source directory (recursively) and emits a `file_detected(path_str)` signal when a file is created or modified. The `WatchHandler` (a `FileSystemEventHandler` subclass) filters out directory events.

### UI (`app/tabs/setup_tab.py`)
A "Watch mode" group box with two checkboxes:
- **"Monitoruj folder źródłowy (watch mode)"** — enables/disables the watchdog observer
- **"Automatycznie konwertuj nowe pliki"** — when checked, newly detected files are converted immediately

Both settings are persisted via QSettings. The watch checkbox emits `watch_toggled(bool)` which the MainWindow connects to.

### MainWindow integration (`app/main_window.py`)
- `_on_watch_toggled(enabled)` — dispatches to `_start_watch()` or `_stop_watch()`
- `_start_watch()` — validates the source directory, creates a `WatchWorker`, connects `file_detected`, starts the thread
- `_stop_watch()` — stops the observer and waits for the thread to join
- `_on_file_detected(path_str)` — debounces duplicates, classifies the file via `scanner.classify_file()`, appends it to the progress tab tree, and optionally starts a single-file conversion (if auto-convert is enabled and no batch conversion is running)
- `_convert_watch_item(item)` — creates a single-item `ConverterThread` (without MOC generation) for the detected file
- `closeEvent` calls `_stop_watch()` before the existing converter cleanup

### Scanner refactoring (`app/workers/scanner.py`)
The `_classify_file` method was extracted into a standalone `classify_file(f: Path) -> FileItem | None` function at module level, so both `ScannerThread` and the watch handler can reuse the same classification logic.

### ProgressTab (`app/tabs/progress_tab.py`)
Added `add_item(item, default_mode)` method to append a single `FileItem` to the existing tree without clearing it, used when watch mode detects new files after an initial scan.

## Verification
- All module imports resolve correctly (`from app.workers.watch_worker import WatchWorker`, etc.)
- `classify_file` is callable as a standalone function and from within `ScannerThread`
- `watchdog` version 6.0.0 installs and satisfies `>=4.0.0` in requirements

## Commit
- `6155eb8` feat: add watch mode with watchdog for auto-detection of new files
