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
        LANG_PL: "Przełącz na angielski (EN)",
        LANG_EN: "Switch to Polish (PL)",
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

    # ================================================================ #
    #  Setup Tab
    # ================================================================ #

    # -- GroupBox titles -- #
    "setup.source_folder": {
        LANG_PL: "Folder źródłowy",
        LANG_EN: "Source folder",
    },
    "setup.output_folder": {
        LANG_PL: "Folder wyjściowy (Obsidian vault)",
        LANG_EN: "Output folder (Obsidian vault)",
    },
    "setup.template_folder": {
        LANG_PL: "Folder szablonów (opcjonalnie)",
        LANG_EN: "Template folder (optional)",
    },
    "setup.conversion_options": {
        LANG_PL: "Opcje konwersji",
        LANG_EN: "Conversion options",
    },
    "setup.tags_attributes": {
        LANG_PL: "Tagi i atrybuty",
        LANG_EN: "Tags & attributes",
    },
    "setup.ai_llm": {
        LANG_PL: "AI / LLM (generowanie tagów i podsumowań)",
        LANG_EN: "AI / LLM (tag & summary generation)",
    },
    "setup.tesseract_path": {
        LANG_PL: "Ścieżka do Tesseract OCR (opcjonalnie)",
        LANG_EN: "Tesseract OCR path (optional)",
    },

    # -- Placeholders -- #
    "setup.src_placeholder": {
        LANG_PL: "Wybierz folder z dokumentami...",
        LANG_EN: "Select document folder...",
    },
    "setup.out_placeholder": {
        LANG_PL: "Wybierz lub utwórz folder vault...",
        LANG_EN: "Select or create vault folder...",
    },
    "setup.template_placeholder": {
        LANG_PL: "Zostaw puste, aby używać domyślnego formatowania",
        LANG_EN: "Leave empty to use default formatting",
    },
    "setup.tags_placeholder": {
        LANG_PL: "np. faktura, 2024, ważne, projektX",
        LANG_EN: "e.g. invoice, 2024, important, projectX",
    },
    "setup.ai_key_placeholder": {
        LANG_PL: "sk-... (dla Ollama/LM Studio zostaw puste)",
        LANG_EN: "sk-... (leave empty for Ollama/LM Studio)",
    },
    "setup.ai_model_placeholder": {
        LANG_PL: "gpt-4o / llama3 / mistral",
        LANG_EN: "gpt-4o / llama3 / mistral",
    },
    "setup.tesseract_placeholder": {
        LANG_PL: "Zostaw puste (auto-detekcja), np. C:\\Program Files\\Tesseract-OCR\\tesseract.exe",
        LANG_EN: "Leave empty (auto-detect), e.g. C:\\Program Files\\Tesseract-OCR\\tesseract.exe",
    },

    # -- Buttons -- #
    "setup.browse": {
        LANG_PL: "Przeglądaj…",
        LANG_EN: "Browse…",
    },
    "setup.scan": {
        LANG_PL: "Skanuj folder źródłowy",
        LANG_EN: "Scan source folder",
    },
    "setup.cancel_scan": {
        LANG_PL: "Anuluj skanowanie",
        LANG_EN: "Cancel scan",
    },
    "setup.export_config": {
        LANG_PL: "Zapisz konfigurację…",
        LANG_EN: "Save configuration…",
    },
    "setup.import_config": {
        LANG_PL: "Wczytaj konfigurację…",
        LANG_EN: "Load configuration…",
    },
    "setup.add_attr": {
        LANG_PL: "+ Dodaj",
        LANG_EN: "+ Add",
    },
    "setup.del_attr": {
        LANG_PL: "– Usuń",
        LANG_EN: "– Remove",
    },

    # -- Form labels -- #
    "setup.ocr_lang_label": {
        LANG_PL: "Język OCR:",
        LANG_EN: "OCR language:",
    },
    "setup.drawing_mode_label": {
        LANG_PL: "Rysunki wielkoformatowe:",
        LANG_EN: "Large-format drawings:",
    },
    "setup.update_mode_label": {
        LANG_PL: "Tryb aktualizacji:",
        LANG_EN: "Update mode:",
    },
    "setup.tags_label": {
        LANG_PL: "Tagi (po przecinku):",
        LANG_EN: "Tags (comma separated):",
    },
    "setup.custom_attrs_label": {
        LANG_PL: "Atrybuty niestandardowe:",
        LANG_EN: "Custom attributes:",
    },
    "setup.depth_label": {
        LANG_PL: "Głębokość:",
        LANG_EN: "Depth:",
    },
    "setup.ai_service_label": {
        LANG_PL: "Serwis AI:",
        LANG_EN: "AI service:",
    },
    "setup.ai_endpoint_label": {
        LANG_PL: "API endpoint:",
        LANG_EN: "API endpoint:",
    },
    "setup.ai_key_label": {
        LANG_PL: "API key:",
        LANG_EN: "API key:",
    },
    "setup.ai_model_label": {
        LANG_PL: "Model:",
        LANG_EN: "Model:",
    },
    "setup.ai_max_chars_label": {
        LANG_PL: "Max długość kontekstu (znaki):",
        LANG_EN: "Max context length (chars):",
    },

    # -- Checkboxes -- #
    "setup.copy_originals": {
        LANG_PL: "Kopiuj oryginalne pliki do vault",
        LANG_EN: "Copy original files to vault",
    },
    "setup.extract_images": {
        LANG_PL: "Wykrywaj i umieszczaj obrazy z dokumentów",
        LANG_EN: "Detect and place images from documents",
    },
    "setup.embed_images_inline": {
        LANG_PL: "Obrazy w miejscu oryginalnym (inline)",
        LANG_EN: "Images at original position (inline)",
    },
    "setup.embed_images_inline_tooltip": {
        LANG_PL: (
            "Zaznaczone: obrazy trafiają w to samo miejsce w tekście, gdzie były "
            "w oryginale. Odznaczone: obrazy nadal są wyciągane do _attachments/, "
            "ale wszystkie trafiają do sekcji \"Osadzone obrazy\" na końcu notatki."
        ),
        LANG_EN: (
            "Checked: images are placed inline at the same spot they occupied "
            "in the original. Unchecked: images are still extracted to "
            "_attachments/, but all of them go into an \"Embedded images\" "
            "section at the end of the note."
        ),
    },
    "setup.ocr_max_side_label": {
        LANG_PL: "Maks. bok obrazu przed OCR (px):",
        LANG_EN: "Max OCR image side (px):",
    },
    "setup.ocr_max_side_tooltip": {
        LANG_PL: (
            "Obrazy większe niż ta wartość są zmniejszane przed OCR. Tesseract "
            "nie zyskuje dokładności powyżej ~300 DPI, a duże skany tylko "
            "spowalniają. 0 = bez limitu."
        ),
        LANG_EN: (
            "Images larger than this are downscaled before OCR. Tesseract gains "
            "no accuracy above ~300 DPI, and oversized scans only slow things "
            "down. 0 = no limit."
        ),
    },
    "setup.process_pool_xml": {
        LANG_PL: "Konwertuj Office w puli procesów (szybciej na wielu rdzeniach)",
        LANG_EN: "Convert Office files in a process pool (faster on many cores)",
    },
    "setup.process_pool_xml_tooltip": {
        LANG_PL: (
            "DOCX/XLSX/PPTX parsowane są w czystym Pythonie, więc wątki nie "
            "skalują ich przez rdzenie (GIL). Pula procesów omija to ograniczenie "
            "dla większych plików. Wymaga więcej pamięci i startuje wolniej."
        ),
        LANG_EN: (
            "DOCX/XLSX/PPTX are parsed in pure Python, so threads cannot scale "
            "them across cores (GIL). A process pool bypasses that for larger "
            "files. Uses more memory and starts slower."
        ),
    },
    "setup.generate_moc": {
        LANG_PL: "Generuj notatkę-indeks (MOC) po konwersji",
        LANG_EN: "Generate index note (MOC) after conversion",
    },
    "setup.folder_tags": {
        LANG_PL: "Dodaj tagi ze ścieżki folderów",
        LANG_EN: "Add tags from folder path",
    },
    "setup.title_dot_replace": {
        LANG_PL: "Zamień kropki w tytule na:",
        LANG_EN: "Replace dots in title with:",
    },
    "setup.ai_auto_tags": {
        LANG_PL: "Auto-generuj tagi",
        LANG_EN: "Auto-generate tags",
    },
    "setup.ai_auto_summary": {
        LANG_PL: "Generuj podsumowanie",
        LANG_EN: "Generate summary",
    },
    "setup.ai_tag_mode_label": {
        LANG_PL: "Tryb tagowania AI",
        LANG_EN: "AI tag mode",
    },
    "setup.ai_tag_mode_free": {
        LANG_PL: "Swobodny (AI generuje własne tagi)",
        LANG_EN: "Free (AI generates its own tags)",
    },
    "setup.ai_tag_mode_restrict": {
        LANG_PL: "Tylko z listy \"Tagi\" (bez nowych)",
        LANG_EN: "Only from the \"Tags\" list (no new ones)",
    },
    "setup.ai_tag_mode_extend": {
        LANG_PL: "Lista \"Tagi\" + AI może dodać nowe",
        LANG_EN: "\"Tags\" list + AI may add new ones",
    },
    "setup.ai_tag_mode_tooltip": {
        LANG_PL: (
            "Kontroluje, jak AI wykorzystuje pole \"Tagi\" (zakładka wyżej): "
            "Swobodny — pole \"Tagi\" dodawane do każdej notatki bez zmian, AI tworzy dodatkowe. "
            "Tylko z listy — AI wybiera z pola \"Tagi\" te, które pasują do treści dokumentu; nic poza listą. "
            "Lista + nowe — jak wyżej, ale AI może też dopisać nowe tagi."
        ),
        LANG_EN: (
            "Controls how the AI uses the \"Tags\" field (above): "
            "Free — the \"Tags\" field is applied to every note as-is, AI adds extra tags. "
            "Only from list — AI selects the ones from \"Tags\" that fit the document's content; nothing outside the list. "
            "List + new — same as above, but AI may also add new tags."
        ),
    },

    # -- Table headers -- #
    "setup.attr_key": {
        LANG_PL: "Klucz",
        LANG_EN: "Key",
    },
    "setup.attr_value": {
        LANG_PL: "Wartość",
        LANG_EN: "Value",
    },

    # -- ComboBox: drawing modes -- #
    "setup.drawing_full": {
        LANG_PL: "Cały dokument (full)",
        LANG_EN: "Full document (full)",
    },
    "setup.drawing_right_side": {
        LANG_PL: "Tylko tabela rysunkowa – A4 prawy dolny róg (right_side)",
        LANG_EN: "Drawing table only – A4 bottom-right (right_side)",
    },
    "setup.drawing_skip": {
        LANG_PL: "Pomiń rysunki wielkoformatowe (skip)",
        LANG_EN: "Skip large-format drawings (skip)",
    },

    # -- ComboBox: update modes -- #
    "setup.update_overwrite": {
        LANG_PL: "Nadpisz wszystkie",
        LANG_EN: "Overwrite all",
    },
    "setup.update_changed": {
        LANG_PL: "Tylko zmienione (wg daty i hash)",
        LANG_EN: "Only changed (by date & hash)",
    },
    "setup.update_skip": {
        LANG_PL: "Pomiń istniejące .md (aktualizacja)",
        LANG_EN: "Skip existing .md (update)",
    },

    # -- AI presets (display names only) -- #
    "setup.ai_preset_custom": {
        LANG_PL: "Własny…",
        LANG_EN: "Custom…",
    },
    "setup.ai_preset_openai": {
        LANG_PL: "OpenAI",
        LANG_EN: "OpenAI",
    },
    "setup.ai_preset_ollama": {
        LANG_PL: "Ollama (lokalny)",
        LANG_EN: "Ollama (local)",
    },
    "setup.ai_preset_lmstudio": {
        LANG_PL: "LM Studio (lokalny)",
        LANG_EN: "LM Studio (local)",
    },

    # -- Tooltips -- #
    "setup.folder_tags_depth_tooltip": {
        LANG_PL: (
            "Ile poziomów folderów (od góry) użyć jako tagi.\n"
            "Np. finanse/faktury/2024 → depth=2 → tagi: finanse, faktury"
        ),
        LANG_EN: (
            "How many folder levels (from the top) to use as tags.\n"
            "E.g. finances/invoices/2024 → depth=2 → tags: finances, invoices"
        ),
    },
    "setup.title_dot_replace_tooltip": {
        LANG_PL: (
            "Zamienia kropki w tytule notatki (nie w rozszerzeniu pliku) na\n"
            "podany znak. Domyślnie wyłączone.\n"
            "Np. „specyfikacja.v1.2.draft” + „_” → „specyfikacja_v1_2_draft”"
        ),
        LANG_EN: (
            "Replaces dots in the note title (never the file extension) with\n"
            "the given string. Disabled by default.\n"
            "E.g. \"specyfikacja.v1.2.draft\" + \"_\" → \"specyfikacja_v1_2_draft\""
        ),
    },
    "setup.ai_max_chars_tooltip": {
        LANG_PL: (
            "Maksymalna liczba znaków dokumentu wysyłana do modelu.\n"
            "Dla modeli lokalnych (Ollama/LM Studio) ustaw mniejszą wartość\n"
            "np. 8000 znaków ≈ 2000 tokenów."
        ),
        LANG_EN: (
            "Maximum number of document characters sent to the model.\n"
            "For local models (Ollama/LM Studio) set a lower value,\n"
            "e.g. 8000 chars ≈ 2000 tokens."
        ),
    },

    # -- File dialogs -- #
    "setup.dialog_source": {
        LANG_PL: "Wybierz folder źródłowy",
        LANG_EN: "Select source folder",
    },
    "setup.dialog_output": {
        LANG_PL: "Wybierz folder vault",
        LANG_EN: "Select vault folder",
    },
    "setup.dialog_templates": {
        LANG_PL: "Wybierz folder z szablonami",
        LANG_EN: "Select templates folder",
    },
    "setup.dialog_tesseract": {
        LANG_PL: "Wskaż tesseract.exe",
        LANG_EN: "Locate tesseract.exe",
    },
    "setup.dialog_save_config": {
        LANG_PL: "Zapisz konfigurację",
        LANG_EN: "Save configuration",
    },
    "setup.dialog_load_config": {
        LANG_PL: "Wczytaj konfigurację",
        LANG_EN: "Load configuration",
    },

    # -- Import/Export messages -- #
    "setup.error_save": {
        LANG_PL: "Błąd zapisu",
        LANG_EN: "Save error",
    },
    "setup.error_save_msg": {
        LANG_PL: "Nie udało się zapisać pliku:\n{0}",
        LANG_EN: "Failed to save file:\n{0}",
    },
    "setup.error_load": {
        LANG_PL: "Błąd odczytu",
        LANG_EN: "Load error",
    },
    "setup.error_load_msg": {
        LANG_PL: "Nie udało się wczytać pliku:\n{0}",
        LANG_EN: "Failed to load file:\n{0}",
    },
    "setup.invalid_format": {
        LANG_PL: "Nieprawidłowy format",
        LANG_EN: "Invalid format",
    },
    "setup.invalid_format_msg": {
        LANG_PL: "Plik JSON musi zawierać obiekt (słownik) na najwyższym poziomie.",
        LANG_EN: "JSON file must contain an object (dictionary) at the top level.",
    },
    "setup.unknown_keys": {
        LANG_PL: "Nieznane klucze",
        LANG_EN: "Unknown keys",
    },
    "setup.unknown_keys_msg": {
        LANG_PL: (
            "Plik zawiera nieznane klucze konfiguracji:\n\n"
            "{0}{1}\n\n"
            "Czy mimo to zaimportować?"
        ),
        LANG_EN: (
            "File contains unknown configuration keys:\n\n"
            "{0}{1}\n\n"
            "Import anyway?"
        ),
    },
    "setup.import_config_title": {
        LANG_PL: "Import konfiguracji",
        LANG_EN: "Import configuration",
    },
    "setup.import_config_confirm": {
        LANG_PL: (
            "Czy na pewno zaimportować konfigurację?\n"
            "Bieżące ustawienia zostaną nadpisane."
        ),
        LANG_EN: (
            "Are you sure you want to import the configuration?\n"
            "Current settings will be overwritten."
        ),
    },

    # ================================================================ #
    #  Progress Tab
    # ================================================================ #

    "progress.ready": {
        LANG_PL: "Gotowy do konwersji.",
        LANG_EN: "Ready for conversion.",
    },
    "progress.file": {
        LANG_PL: "Nazwa pliku",
        LANG_EN: "File name",
    },
    "progress.type": {
        LANG_PL: "Typ",
        LANG_EN: "Type",
    },
    "progress.pages": {
        LANG_PL: "Stron",
        LANG_EN: "Pages",
    },
    "progress.size": {
        LANG_PL: "Rozmiar",
        LANG_EN: "Size",
    },
    "progress.drawing_mode": {
        LANG_PL: "Tryb rysunku",
        LANG_EN: "Drawing mode",
    },
    "progress.status": {
        LANG_PL: "Status",
        LANG_EN: "Status",
    },
    "progress.select_all": {
        LANG_PL: "Zaznacz wszystkie",
        LANG_EN: "Select all",
    },
    "progress.deselect_all": {
        LANG_PL: "Odznacz wszystkie",
        LANG_EN: "Deselect all",
    },
    "progress.start": {
        LANG_PL: "Rozpocznij konwersję",
        LANG_EN: "Start conversion",
    },
    "progress.cancel": {
        LANG_PL: "Anuluj konwersję",
        LANG_EN: "Cancel conversion",
    },
    "progress.open_output": {
        LANG_PL: "Otwórz folder wynikowy",
        LANG_EN: "Open output folder",
    },
    "progress.clear_log": {
        LANG_PL: "Wyczyść log",
        LANG_EN: "Clear log",
    },
    "progress.open_obsidian": {
        LANG_PL: "Otwórz w Obsidianie",
        LANG_EN: "Open in Obsidian",
    },
    "progress.not_vault": {
        LANG_PL: "Folder nie jest vaultem Obsidian (brak folderu .obsidian)",
        LANG_EN: "Not an Obsidian vault (.obsidian folder missing)",
    },
    "progress.conversion_done": {
        LANG_PL: "Konwersja zakończona.",
        LANG_EN: "Conversion finished.",
    },
    "progress.conversion_done_log": {
        LANG_PL: "=== Konwersja zakończona ===",
        LANG_EN: "=== Conversion finished ===",
    },
    "progress.found_files": {
        LANG_PL: "Znaleziono {0} plików, w tym {1} rysunków wielkoformatowych.",
        LANG_EN: "Found {0} files, including {1} large-format drawings.",
    },
    "progress.selected_count": {
        LANG_PL: "Wybrano {0} z {1} plików do konwersji.",
        LANG_EN: "Selected {0} of {1} files for conversion.",
    },

    # -- File type labels -- #
    "filetype.pdf_text": {
        LANG_PL: "PDF (tekst)",
        LANG_EN: "PDF (text)",
    },
    "filetype.pdf_scan": {
        LANG_PL: "PDF (skan)",
        LANG_EN: "PDF (scan)",
    },
    "filetype.image": {
        LANG_PL: "Obraz",
        LANG_EN: "Image",
    },
    "filetype.docx": {
        LANG_PL: "DOCX",
        LANG_EN: "DOCX",
    },
    "filetype.xlsx": {
        LANG_PL: "XLSX",
        LANG_EN: "XLSX",
    },
    "filetype.pptx": {
        LANG_PL: "PPTX",
        LANG_EN: "PPTX",
    },
    "filetype.doc": {
        LANG_PL: "DOC (stary)",
        LANG_EN: "DOC (legacy)",
    },
    "filetype.xls": {
        LANG_PL: "XLS (stary)",
        LANG_EN: "XLS (legacy)",
    },
    "filetype.txt": {
        LANG_PL: "TXT",
        LANG_EN: "TXT",
    },
    "filetype.markdown": {
        LANG_PL: "Markdown",
        LANG_EN: "Markdown",
    },
    "filetype.csv": {
        LANG_PL: "CSV",
        LANG_EN: "CSV",
    },
    "filetype.html": {
        LANG_PL: "HTML",
        LANG_EN: "HTML",
    },
    "filetype.rtf": {
        LANG_PL: "RTF",
        LANG_EN: "RTF",
    },
    "filetype.epub": {
        LANG_PL: "EPUB",
        LANG_EN: "EPUB",
    },
    "filetype.email": {
        LANG_PL: "E-mail",
        LANG_EN: "E-mail",
    },
    "filetype.odt": {
        LANG_PL: "ODT",
        LANG_EN: "ODT",
    },
    "filetype.ods": {
        LANG_PL: "ODS",
        LANG_EN: "ODS",
    },
    "filetype.odp": {
        LANG_PL: "ODP",
        LANG_EN: "ODP",
    },
    "filetype.heic": {
        LANG_PL: "HEIC",
        LANG_EN: "HEIC",
    },
    "filetype.old_doc": {
        LANG_PL: "Stary Office",
        LANG_EN: "Legacy Office",
    },
    "filetype.archive": {
        LANG_PL: "Archiwum",
        LANG_EN: "Archive",
    },
    "filetype.other": {
        LANG_PL: "Inny",
        LANG_EN: "Other",
    },

    # -- Drawing mode labels -- #
    "drawing.full": {
        LANG_PL: "Cały dokument",
        LANG_EN: "Full document",
    },
    "drawing.right_side": {
        LANG_PL: "Tabela rysunkowa",
        LANG_EN: "Drawing table",
    },
    "drawing.skip": {
        LANG_PL: "Pomiń",
        LANG_EN: "Skip",
    },

    # ================================================================ #
    #  Preview Tab
    # ================================================================ #

    "preview.title": {
        LANG_PL: "Podgląd Markdown",
        LANG_EN: "Markdown Preview",
    },
    "preview.back": {
        LANG_PL: "◀ Powrót do konwersji",
        LANG_EN: "◀ Back to conversion",
    },
    "preview.back_tooltip": {
        LANG_PL: "Wróć do listy plików",
        LANG_EN: "Return to file list",
    },
    "preview.preview_of": {
        LANG_PL: "Podgląd: {0}",
        LANG_EN: "Preview: {0}",
    },
    "preview.converting": {
        LANG_PL: "Konwertowanie…",
        LANG_EN: "Converting…",
    },
    "preview.generating": {
        LANG_PL: "Trwa generowanie podglądu…",
        LANG_EN: "Generating preview…",
    },
    "preview.info": {
        LANG_PL: "To jest podgląd pojedynczego pliku. Wróć do konwersji, aby zapisać wszystkie pliki.",
        LANG_EN: "This is a single file preview. Return to conversion to save all files.",
    },
    "preview.error_title": {
        LANG_PL: "Błąd podglądu",
        LANG_EN: "Preview error",
    },
    "preview.error_prefix": {
        LANG_PL: "[Błąd generowania podglądu]",
        LANG_EN: "[Preview generation error]",
    },

    # ================================================================ #
    #  Search Tab
    # ================================================================ #

    "search.title": {
        LANG_PL: "Szukaj w skonwertowanych plikach",
        LANG_EN: "Search in converted files",
    },
    "search.placeholder": {
        LANG_PL: "Wpisz szukaną frazę…",
        LANG_EN: "Enter search phrase…",
    },
    "search.button": {
        LANG_PL: "Szukaj",
        LANG_EN: "Search",
    },
    "search.enter_query": {
        LANG_PL: "Wpisz szukaną frazę.",
        LANG_EN: "Enter a search phrase.",
    },
    "search.no_output_dir": {
        LANG_PL: "Nie skonfigurowano folderu wyjściowego.",
        LANG_EN: "No output folder configured.",
    },
    "search.output_not_exist": {
        LANG_PL: "Folder wyjściowy nie istnieje.",
        LANG_EN: "Output folder does not exist.",
    },
    "search.searching": {
        LANG_PL: "Szukanie…",
        LANG_EN: "Searching…",
    },
    "search.no_results": {
        LANG_PL: "Brak wyników.",
        LANG_EN: "No results.",
    },
    "search.results_count": {
        LANG_PL: "Znaleziono {0} wyników.",
        LANG_EN: "Found {0} results.",
    },

    # ================================================================ #
    #  Progress Tab – Filter & Select
    # ================================================================ #

    "progress.filter_placeholder": {
        LANG_PL: "Filtruj pliki…",
        LANG_EN: "Filter files…",
    },
    "progress.filter_all_types": {
        LANG_PL: "Wszystkie typy",
        LANG_EN: "All types",
    },
    "progress.invert": {
        LANG_PL: "Odwróć",
        LANG_EN: "Invert",
    },
    "progress.select_type": {
        LANG_PL: "Zaznacz wg typu",
        LANG_EN: "Select by type",
    },
    "progress.unsupported_count": {
        LANG_PL: "{0} nieobsługiwanych",
        LANG_EN: "{0} unsupported",
    },
    "progress.stats_format": {
        LANG_PL: "{0} plików · {1} wybrano{2}",
        LANG_EN: "{0} files · {1} selected{2}",
    },
    "progress.unsupported_hint": {
        LANG_PL: "⚠ Pliki nieobsługiwane (załączone jako notatki referencyjne)",
        LANG_EN: "⚠ Unsupported files (attached as reference notes)",
    },
    "sync.new": {
        LANG_PL: 'Nowy',
        LANG_EN: 'New',
    },
    "sync.changed": {
        LANG_PL: 'Zmieniony',
        LANG_EN: 'Changed',
    },
    "sync.unchanged": {
        LANG_PL: 'Bez zmian',
        LANG_EN: 'Unchanged',
    },
    "sync.manual": {
        LANG_PL: 'Zaktualizowana ręcznie',
        LANG_EN: 'Updated manually',
    },
    "sync.manual_tip": {
        LANG_PL: 'Notatka została zaktualizowana z innego pliku (spoza folderu lub ze skrzynki vaultu). Starsza wersja ze źródła jej nie nadpisze.',
        LANG_EN: 'The note was updated from another file (outside the folder or from the vault inbox). The older source version will not overwrite it.',
    },
    "sync.unsupported": {
        LANG_PL: 'Nieobsługiwany',
        LANG_EN: 'Unsupported',
    },
    "sync.remove": {
        LANG_PL: 'Do usunięcia',
        LANG_EN: 'To remove',
    },
    "sync.remove_tip": {
        LANG_PL: 'Plik źródłowy tej notatki został usunięty. Zaznaczona notatka i jej załączniki trafią do .trash/ w vaulcie.',
        LANG_EN: "The source file of this note was deleted. If checked, the note and its attachments are moved to the vault's .trash/.",
    },
    "sync.inbox": {
        LANG_PL: 'Skrzynka vaultu',
        LANG_EN: 'Vault inbox',
    },
    "sync.external": {
        LANG_PL: 'Spoza folderu',
        LANG_EN: 'From elsewhere',
    },
    "sync.replaces": {
        LANG_PL: 'Zastąpi notatkę',
        LANG_EN: 'Replaces note',
    },
    "sync.summary": {
        LANG_PL: 'Nowe: {} · Zmienione: {} · Bez zmian: {} · Do usunięcia: {}',
        LANG_EN: 'New: {} · Changed: {} · Unchanged: {} · To remove: {}',
    },
    "progress.inbox": {
        LANG_PL: '📥 Skrzynka vaultu',
        LANG_EN: '📥 Vault inbox',
    },
    "progress.inbox_tip": {
        LANG_PL: 'Znajdź dokumenty (PDF, DOCX, …) wrzucone bezpośrednio do vaultu i skonwertuj je na miejscu — oryginał trafi do _attachments/',
        LANG_EN: 'Find documents (PDF, DOCX, …) dropped directly into the vault and convert them in place — the original goes to _attachments/',
    },
    "progress.add_external": {
        LANG_PL: '➕ Dodaj pliki z zewnątrz…',
        LANG_EN: '➕ Add files from elsewhere…',
    },
    "progress.add_external_tip": {
        LANG_PL: 'Dodaj pliki spoza folderu źródłowego (np. z Pobranych) do wybranego folderu vaultu albo zastąp nimi istniejącą notatkę',
        LANG_EN: 'Add files from outside the source folder (e.g. Downloads) to a vault folder, or replace an existing note with one',
    },
    "dialog.inbox_empty": {
        LANG_PL: 'Skrzynka vaultu jest pusta',
        LANG_EN: 'Vault inbox is empty',
    },
    "dialog.inbox_empty_msg": {
        LANG_PL: 'Nie znaleziono w vaulcie nieskonwertowanych dokumentów.',
        LANG_EN: 'No unconverted documents were found in the vault.',
    },
    "dialog.pick_files": {
        LANG_PL: 'Wybierz pliki do dodania',
        LANG_EN: 'Choose files to add',
    },
    "dialog.place_title": {
        LANG_PL: 'Gdzie umieścić notatki?',
        LANG_EN: 'Where should the notes go?',
    },
    "dialog.place_msg": {
        LANG_PL: 'Wybierz folder w vaulcie dla {} plików albo zastąp istniejącą notatkę (tylko dla jednego pliku).',
        LANG_EN: 'Choose a vault folder for {} file(s), or replace an existing note (single file only).',
    },
    "dialog.place_folder": {
        LANG_PL: 'Folder w vaulcie…',
        LANG_EN: 'Vault folder…',
    },
    "dialog.place_replace": {
        LANG_PL: 'Zastąp notatkę…',
        LANG_EN: 'Replace note…',
    },
    "dialog.pick_vault_folder": {
        LANG_PL: 'Wybierz folder w vaulcie',
        LANG_EN: 'Choose a folder in the vault',
    },
    "dialog.pick_note": {
        LANG_PL: 'Wybierz notatkę do zastąpienia',
        LANG_EN: 'Choose the note to replace',
    },
    "dialog.outside_vault": {
        LANG_PL: 'Poza vaultem',
        LANG_EN: 'Outside the vault',
    },
    "dialog.outside_vault_msg": {
        LANG_PL: 'Wybrana ścieżka nie leży w folderze wyjściowym (vaulcie).',
        LANG_EN: 'The chosen path is not inside the output folder (vault).',
    },
    "dialog.confirm_prune": {
        LANG_PL: 'Usuwanie notatek',
        LANG_EN: 'Removing notes',
    },
    "dialog.confirm_prune_msg": {
        LANG_PL: '{} notatek, których pliki źródłowe zostały usunięte, zostanie przeniesionych (z załącznikami) do folderu .trash/ w vaulcie. Kontynuować?',
        LANG_EN: "{} note(s) whose source files were deleted will be moved (with attachments) to the vault's .trash/ folder. Continue?",
    },
    "log.pruned": {
        LANG_PL: 'Przeniesiono do .trash: {}',
        LANG_EN: 'Moved to .trash: {}',
    },
}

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
    s = _get_settings()
    s.setValue("language", lang)
    s.sync()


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
