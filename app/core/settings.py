"""Read AllTOMd GUI settings without PyQt6 — so the CLI can reuse them.

Two sources share one key format (the GUI's QSettings keys):

* the live settings the desktop app saved (Windows registry
  ``HKCU\\Software\\AllTOMd\\AllTOMd``; elsewhere via QSettings when PyQt6 is
  installed), and
* a JSON file made with the GUI's "Export settings" button.

``settings_to_options`` maps those raw strings onto CLI option names, so
``--app-settings`` / ``--config`` give an agent exactly the conversion setup
the user configured in the app. Explicit CLI flags still override them.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ORG = "AllTOMd"
APP = "AllTOMd"

# GUI combo indices → option values (must match app/tabs/setup_tab.py order).
_DRAWING_MODES = ["full", "right_side", "skip"]
_UPDATE_MODES = ["overwrite", "changed_only", "skip"]
_AI_PRESETS = ["custom", "openai", "ollama", "lmstudio"]
_AI_TAG_MODES = ["free", "restrict", "extend"]


def _read_registry() -> dict[str, str] | None:
    import winreg

    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\{ORG}\{APP}")
    except OSError:
        return None
    data: dict[str, str] = {}
    with key:
        i = 0
        while True:
            try:
                name, value, _ = winreg.EnumValue(key, i)
            except OSError:
                break
            data[name] = "" if value is None else str(value)
            i += 1
    return data


def _read_qsettings() -> dict[str, str] | None:
    try:
        from PyQt6.QtCore import QSettings
    except ImportError:
        return None
    s = QSettings(ORG, APP)
    keys = s.allKeys()
    if not keys:
        return None
    return {k: str(s.value(k, "")) for k in keys}


def load_app_settings() -> dict[str, str] | None:
    """Return the desktop app's saved settings, or None if it never ran here."""
    if sys.platform == "win32":
        data = _read_registry()
        if data is not None:
            return data
    return _read_qsettings()


def load_settings_file(path: Path) -> dict[str, str]:
    """Load a JSON settings file exported from the GUI (or hand-written)."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    data.pop("ai_key", None)  # never take a key from a file — same rule as the GUI
    return {str(k): "" if v is None else str(v) for k, v in data.items()}


def _bool(v: str) -> bool:
    return str(v).strip().lower() in ("true", "1", "yes")


def _index(v: str, table: list[str]) -> str | None:
    try:
        i = int(v)
    except (TypeError, ValueError):
        return None
    return table[i] if 0 <= i < len(table) else None


def settings_to_options(raw: dict[str, str], include_paths: bool = True) -> dict:
    """Map GUI setting keys onto CLI option names (``args`` attribute names).

    Only keys present in *raw* are returned, so callers can layer them under
    explicit CLI flags. ``include_paths=False`` drops source/output dirs.
    """
    o: dict = {}

    def has(k: str) -> bool:
        return k in raw and raw[k] != ""

    if include_paths:
        if has("source_dir"):
            o["source"] = raw["source_dir"]
        if has("output_dir"):
            o["output"] = raw["output_dir"]
    if has("template_dir"):
        o["template_dir"] = raw["template_dir"]
    if has("tesseract_cmd"):
        o["tesseract"] = raw["tesseract_cmd"]
    if has("ocr_lang"):
        o["ocr_lang"] = raw["ocr_lang"]

    for key, opt in (
        ("copy_originals", "copy_originals"),
        ("extract_images", "extract_images"),
        ("embed_images_inline", "embed_images_inline"),
        ("process_pool_xml", "process_pool_xml"),
        ("generate_moc", "moc"),
        ("folder_tags_enabled", "folder_tags"),
        ("ai_tags", "ai_auto_tags"),
        ("ai_summary", "ai_auto_summary"),
    ):
        if has(key):
            o[opt] = _bool(raw[key])

    for key, opt in (
        ("ocr_max_side", "ocr_max_side"),
        ("folder_tags_depth", "folder_tags_depth"),
        ("ai_max_chars", "ai_max_chars"),
    ):
        if has(key):
            try:
                o[opt] = int(raw[key])
            except ValueError:
                pass

    for key, opt, table in (
        ("drawing_mode", "drawing_mode", _DRAWING_MODES),
        ("update_mode", "update_mode", _UPDATE_MODES),
        ("ai_preset_index", "ai_preset", _AI_PRESETS),
        ("ai_tag_mode_index", "ai_tag_mode", _AI_TAG_MODES),
    ):
        if has(key):
            val = _index(raw[key], table)
            if val:
                o[opt] = val

    if has("tags"):
        o["tags"] = raw["tags"]

    if has("title_dot_replace_enabled"):
        o["title_dot_replacement"] = (
            raw.get("title_dot_replace_char", "_").strip()
            if _bool(raw["title_dot_replace_enabled"]) else ""
        )

    if has("ai_endpoint"):
        o["ai_endpoint"] = raw["ai_endpoint"]
    if has("ai_model"):
        o["ai_model"] = raw["ai_model"]
    if has("ai_key"):
        from app.utils.crypto import decrypt_api_key
        try:
            o["ai_key"] = decrypt_api_key(raw["ai_key"])
        except Exception:
            pass

    attrs: dict[str, str] = {}
    for k, v in raw.items():
        m = re.fullmatch(r"custom_attr_key_(\d+)", k)
        if m and v.strip():
            attrs[v.strip()] = raw.get(f"custom_attr_val_{m.group(1)}", "").strip()
    if attrs:
        o["attrs"] = attrs

    return o
