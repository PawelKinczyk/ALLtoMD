# Task 4 Report: i18n PL/EN Support

## Files changed

- **Created**: `app/utils/i18n.py` — Translation dictionary with `tr(key, lang)` function, `get_language()`/`set_language()` helpers using QSettings, constants for PL/EN.
- **Modified**: `app/ui/ribbon.py` — Added `lang_btn` (PL/EN toggle) to the ribbon bar, `retranslate(lang)` method to update all button tooltips, and `_is_dark` state tracking for theme-aware tooltip translation.
- **Modified**: `app/main_window.py` — Wired `_toggle_language()` to the ribbon button; added `_retranslate_ui()` to update window title, ribbon, status bar, and propagate to tabs via optional `retranslate()` methods; replaced all hardcoded Polish strings with `tr()` calls across status messages, dialog titles, and button tooltips.

## Design

- **Translation dict**: Keyed by semantic identifiers (e.g., `"status.ready"`, `"dialog.no_output_dir"`), each mapping to `{LANG_PL: ..., LANG_EN: ...}`.
- **`tr(key, lang=None)`**: Returns the translated string. When `lang` is omitted, reads the persisted language from QSettings (`"language"` key).
- **Language persistence**: `set_language()` writes to `QSettings("AllTOMd", "AllTOMd")`, shared with the existing settings in MainWindow.
- **Tab propagation**: `_retranslate_ui()` calls `retranslate(lang)` on any tab that implements it (using `getattr`/`callable` guard), making it straightforward to add i18n to tabs in future tasks.
