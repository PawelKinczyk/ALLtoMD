"""Watch mode worker — monitors a directory for new/modified files using watchdog."""

from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


class WatchHandler(FileSystemEventHandler):
    """File system event handler that calls a callback on file creation/modification."""

    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def on_created(self, event):
        if not event.is_directory:
            self.callback(event.src_path)

    def on_modified(self, event):
        if not event.is_directory:
            self.callback(event.src_path)


class WatchWorker(QThread):
    """Monitors a directory for new/modified files and emits file_detected signals.

    Runs a watchdog Observer in a background thread.  Call stop() from the
    main thread to shut down gracefully.
    """

    file_detected = pyqtSignal(str)  # path to the detected file

    def __init__(self, source_dir: Path):
        super().__init__()
        self.source_dir = source_dir
        self._observer: Observer | None = None

    def run(self):
        self._observer = Observer()
        handler = WatchHandler(lambda p: self.file_detected.emit(p))
        self._observer.schedule(handler, str(self.source_dir), recursive=True)
        self._observer.start()
        self._observer.join()  # blocks until stop() is called

    def stop(self):
        """Request the observer to stop and wait for the thread to finish."""
        if self._observer:
            self._observer.stop()
            self._observer.join(2.0)
