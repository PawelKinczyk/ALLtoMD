# Faza 4 – UI/UX polerka (Design Spec)

**Data:** 2026-07-06
**Status:** ✅ zatwierdzone (bez pytań per user request)

---

## Zadania

### 4.5 – Ikonki SVG zamiast unicode w ribbonie

`resources/icons/{setup,progress,preview,search}.svg` (16x16). Fallback do unicode.

### 4.6 – Status konwersji w kolumnie

Dodatkowa kolumna "Status" w drzewie ProgressTab. ✓/✗/⏳ po konwersji.

### 4.7 – Drag & drop plików

DropLineEdit akceptuje też pliki. Nowe pliki skanowane pojedynczo i dodawane do listy.

### 4.8 – Płynny progress bar

QPropertyAnimation między wartościami — animowane przejście zamiast skoków.

### 4.9 – i18n PL/EN

Słownik tłumaczeń `app/utils/i18n.py`. Funkcja `tr(key, lang)`. QSettings `language`.

---

## Pliki

| Plik | Akcja |
|------|-------|
| `resources/icons/*.svg` | NOWY (4 pliki) |
| `app/utils/i18n.py` | NOWY |
| `app/ui/ribbon.py` | MODYFIKUJ — ikonki SVG |
| `app/tabs/progress_tab.py` | MODYFIKUJ — kolumna status, progress bar |
| `app/tabs/setup_tab.py` | MODYFIKUJ — DropLineEdit pliki |
| `app/main_window.py` | MODYFIKUJ — przełącznik języka |
