"""Internationalization support for AllTOMd.

Provides a translation dictionary and a tr() function for Polish (default)
and English language support. Language choice is persisted via QSettings
under the ``language`` key.
"""

from PyQt6.QtCore import QSettings

# --------------------------------------------------------------------------- #
#  Constants
# --------------------------------------------------------------------------- #

LANG_PL = "pl"
LANG_EN = "en"
SUPPORTED_LANGUAGES = (LANG_PL, LANG_EN)
DEFAULT_LANGUAGE = LANG_PL

# --------------------------------------------------------------------------- #
#  Translation dictionary
# --------------------------------------------------------------------------- #
# Keys are semantic identifiers. Each maps to ``{LANG_PL: str, LANG_EN: str}``.
# The default language is Polish.

_TRANSLATIONS: dict[str, dict[str, str]] = {
    # ---- Ribbon bar ---- #
    "ribbon.config": {
        LANG_PL: "Konfiguracja",
        LANG_EN: "Setup",
    },
    "ribbon.conversion": {
        LANG_PL: "Konwersja",
        LANG_EN: "Conversion",
    },
    "ribbon.preview": {
        LANG_PL: "Podgląd",
        LANG_EN: "Preview",
    },
    "ribbon.search": {
        LANG_PL: "Szukaj",
        LANG_EN: "Search",
    },
    "ribbon.toggle_theme": {
        LANG_PL: "Przełącz motyw (ciemny / jasny)",
        LANG_EN: "Toggle theme (dark / light)",
    },
    "ribbon.toggle_light": {
        LANG_PL: "Przełącz na jasny motyw",
        LANG_EN: "Switch to light theme",
    },
    "ribbon.toggle_dark": {
        LANG_PL: "Przełącz na ciemny motyw",
        LANG_EN: "Switch to dark theme",
    },
    "ribbon.lang": {
        LANG_PL: "Przełącz język na angielski",
        LANG_EN: "Switch language to Polish",
    },

    # ---- Status bar ---- #
    "status.ready": {
        LANG_PL: "Gotowy.",
        LANG_EN: "Ready.",
    },
    "status.scanning": {
        LANG_PL: "Skanowanie…",
        LANG_EN: "Scanning…",
    },
    "status.scan_done": {
        LANG_PL: "Skanowanie zakończone. Znaleziono {0} plików.",
        LANG_EN: "Scan finished. Found {0} files.",
    },
    "status.scan_cancelled": {
        LANG_PL: "Skanowanie anulowane.",
        LANG_EN: "Scan cancelled.",
    },
    "status.scan_cancelling": {
        LANG_PL: "Anulowanie skanowania…",
        LANG_EN: "Cancelling scan…",
    },
    "status.converting": {
        LANG_PL: "Konwersja w toku…",
        LANG_EN: "Conversion in progress…",
    },
    "status.convert_done": {
        LANG_PL: "Konwersja zakończona.",
        LANG_EN: "Conversion finished.",
    },
    "status.convert_cancelled": {
        LANG_PL: "Konwersja anulowana.",
        LANG_EN: "Conversion cancelled.",
    },
    "status.convert_cancelling": {
        LANG_PL: "Anulowanie konwersji…",
        LANG_EN: "Cancelling conversion…",
    },
    "status.watch_active": {
        LANG_PL: "Watch mode aktywny — monitorowanie folderu źródłowego.",
        LANG_EN: "Watch mode active — monitoring source folder.",
    },
    "status.watch_disabled": {
        LANG_PL: "Watch mode wyłączony.",
        LANG_EN: "Watch mode disabled.",
    },
    "status.watch_detected": {
        LANG_PL: "Watch mode — wykryto: {0}",
        LANG_EN: "Watch mode — detected: {0}",
    },
    "status.watch_converting": {
        LANG_PL: "Konwersja (watch): {0}",
        LANG_EN: "Converting (watch): {0}",
    },
    "status.tesseract_ok": {
        LANG_PL: "Tesseract {0} – gotowy.",
        LANG_EN: "Tesseract {0} – ready.",
    },
    "status.tesseract_auto": {
        LANG_PL: "Tesseract {0} – wykryto automatycznie: {1}",
        LANG_EN: "Tesseract {0} – auto-detected: {1}",
    },
    "status.tesseract_user": {
        LANG_PL: "Tesseract {0} (ścieżka użytkownika) – gotowy.",
        LANG_EN: "Tesseract {0} (user path) – ready.",
    },
    "status.attachment_extracted": {
        LANG_PL: "Wydobyto {0} obraz(ów) z {1}",
        LANG_EN: "Extracted {0} image(s) from {1}",
    },

    # ---- Dialogs ---- #
    "dialog.conversion_in_progress": {
        LANG_PL: "Konwersja w toku",
        LANG_EN: "Conversion in progress",
    },
    "dialog.confirm_exit": {
        LANG_PL: (
            "Konwersja jest w toku. Czy na pewno chcesz przerwać "
            "i zamknąć aplikację?"
        ),
        LANG_EN: (
            "Conversion is in progress. Are you sure you want to "
            "cancel and close the app?"
        ),
    },
    "dialog.no_output_dir": {
        LANG_PL: "Brak folderu wyjściowego",
        LANG_EN: "No output folder",
    },
    "dialog.no_output_dir_msg": {
        LANG_PL: "Wskaż folder vault w zakładce Konfiguracja.",
        LANG_EN: "Set the vault folder in the Setup tab.",
    },
    "dialog.no_files": {
        LANG_PL: "Brak plików",
        LANG_EN: "No files",
    },
    "dialog.no_files_msg": {
        LANG_PL: "Nie wybrano żadnych plików do konwersji.",
        LANG_EN: "No files selected for conversion.",
    },
    "dialog.no_source_dir": {
        LANG_PL: "Brak folderu źródłowego",
        LANG_EN: "No source folder",
    },
    "dialog.no_source_dir_msg": {
        LANG_PL: (
            "Wskaż prawidłowy folder źródłowy przed włączeniem watch mode."
        ),
        LANG_EN: (
            "Specify a valid source folder before enabling watch mode."
        ),
    },
    "dialog.tesseract_missing": {
        LANG_PL: "Brak Tesseract OCR",
        LANG_EN: "Tesseract OCR missing",
    },
    "dialog.tesseract_missing_msg": {
        LANG_PL: (
            "Nie wykryto Tesseract OCR.\n\n"
            "Pobierz: https://github.com/UB-Mannheim/tesseract/wiki\n"
            "Wymagane języki: pol, eng\n\n"
            "Możesz też wskazać tesseract.exe ręcznie w sekcji\n"
            "\"Ścieżka do Tesseract OCR\" w zakładce Konfiguracja.\n\n"
            "Szczegóły: {0}"
        ),
        LANG_EN: (
            "Tesseract OCR not detected.\n\n"
            "Download: https://github.com/UB-Mannheim/tesseract/wiki\n"
            "Required languages: pol, eng\n\n"
            "You can also point to tesseract.exe manually in the\n"
            "\"Tesseract OCR path\" section of the Setup tab.\n\n"
            "Details: {0}"
        ),
    },

    # ---- Window ---- #
    "window.title": {
        LANG_PL: "AllTOMd – Konwerter do Obsidian",
        LANG_EN: "AllTOMd – Obsidian Converter",
    },
}

# --------------------------------------------------------------------------- #
#  QSettings helper (cached instance)
# --------------------------------------------------------------------------- #

_settings: QSettings | None = None


def _get_settings() -> QSettings:
    global _settings
    if _settings is None:
        _settings = QSettings("AllTOMd", "AllTOMd")
    return _settings


# --------------------------------------------------------------------------- #
#  Public API
# --------------------------------------------------------------------------- #


def get_language() -> str:
    """Return the current language code from QSettings, or the default."""
    return _get_settings().value("language", DEFAULT_LANGUAGE, type=str)


def set_language(lang: str) -> None:
    """Persist the chosen language to QSettings."""
    if lang not in SUPPORTED_LANGUAGES:
        lang = DEFAULT_LANGUAGE
    _get_settings().setValue("language", lang)


def tr(key: str, lang: str | None = None) -> str:
    """Translate *key* to *lang*.

    When *lang* is ``None`` (the default) the current persisted language
    (see :func:`get_language`) is used.
    If the key is not found the key itself is returned as a fallback.
    """
    if lang is None:
        lang = get_language()
    entry = _TRANSLATIONS.get(key)
    if entry is None:
        return key
    return entry.get(lang, entry.get(DEFAULT_LANGUAGE, key))
