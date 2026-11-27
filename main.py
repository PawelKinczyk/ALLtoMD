import sys
import traceback
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QPalette, QColor
from PyQt6.QtCore import Qt, QSettings

from app.main_window import MainWindow
from app.ui.theme import apply_theme, get_theme

import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("alltomd.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)


def _exception_hook(exc_type, exc_value, exc_tb):
    """Global exception handler — logs and shows a dialog on unhandled errors."""
    tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    logging.critical(f"Unhandled exception:\n{tb_str}")
    QMessageBox.critical(None, "Błąd krytyczny / Critical Error",
                         f"Unhandled exception:\n\n{tb_str}")
    sys.__excepthook__(exc_type, exc_value, exc_tb)

sys.excepthook = _exception_hook


def apply_dark_theme(app: QApplication):
    """Legacy QPalette-based dark theme — kept as fallback."""
    app.setStyle("Fusion")
    palette = QPalette()
    dark = QColor(30, 30, 30)
    mid = QColor(50, 50, 50)
    light = QColor(200, 200, 200)
    accent = QColor(100, 180, 255)

    palette.setColor(QPalette.ColorRole.Window, dark)
    palette.setColor(QPalette.ColorRole.WindowText, light)
    palette.setColor(QPalette.ColorRole.Base, QColor(20, 20, 20))
    palette.setColor(QPalette.ColorRole.AlternateBase, mid)
    palette.setColor(QPalette.ColorRole.ToolTipBase, dark)
    palette.setColor(QPalette.ColorRole.ToolTipText, light)
    palette.setColor(QPalette.ColorRole.Text, light)
    palette.setColor(QPalette.ColorRole.Button, mid)
    palette.setColor(QPalette.ColorRole.ButtonText, light)
    palette.setColor(QPalette.ColorRole.BrightText, Qt.GlobalColor.red)
    palette.setColor(QPalette.ColorRole.Link, accent)
    palette.setColor(QPalette.ColorRole.Highlight, accent)
    palette.setColor(QPalette.ColorRole.HighlightedText, dark)
    app.setPalette(palette)


def main():
    # Required for ProcessPoolExecutor workers (Office XML conversion) under
    # PyInstaller/frozen builds and Windows spawn semantics.
    from app.core.xml_workers import freeze_support
    freeze_support()

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # Apply Obsidian theme from QSS (preferred), fallback to QPalette
    theme = get_theme()
    try:
        apply_theme(app, theme)
    except Exception:
        apply_dark_theme(app)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
