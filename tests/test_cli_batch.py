"""CLI / batch layer — multi-input collection, settings mapping, JSON output, AI fallback."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from app.core.batch import (  # noqa: E402
    InputError, Selection, collect_items, common_base, expand_inputs, parse_extensions,
)
from app.core.settings import settings_to_options  # noqa: E402
from app.models.file_item import DrawingMode  # noqa: E402
from app.utils.llm import pick_chat_model  # noqa: E402


def _tree(tmp_path: Path) -> Path:
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    (tmp_path / "other").mkdir()
    (src / "a.txt").write_text("Note A body text.", encoding="utf-8")
    (src / "sub" / "b.csv").write_text("x,y\n1,2\n", encoding="utf-8")
    (src / "sub" / "skip.txt").write_text("skip", encoding="utf-8")
    (tmp_path / "other" / "c.html").write_text("<p>c</p>", encoding="utf-8")
    return src


# ---------------------------------------------------------------- batch ---

def test_mixed_inputs_share_common_base(tmp_path):
    src = _tree(tmp_path)
    inputs = expand_inputs([src, tmp_path / "other" / "c.html"])
    items, base = collect_items(inputs)
    assert base == tmp_path.resolve()
    names = sorted(i.source_path.name for i in items)
    assert names == ["a.txt", "b.csv", "c.html", "skip.txt"]


def test_single_folder_is_its_own_base(tmp_path):
    src = _tree(tmp_path)
    _, base = collect_items(expand_inputs([src]))
    assert base == src.resolve()


def test_glob_pattern_expanded(tmp_path):
    src = _tree(tmp_path)
    inputs = expand_inputs([str(src / "**" / "*.txt")])
    assert sorted(p.name for p in inputs) == ["a.txt", "skip.txt"]


def test_missing_path_and_empty_glob_raise(tmp_path):
    with pytest.raises(InputError):
        expand_inputs([tmp_path / "nope"])
    with pytest.raises(InputError):
        expand_inputs([str(tmp_path / "*.nothing")])


def test_selection_filters(tmp_path):
    src = _tree(tmp_path)
    sel = Selection(exclude=["skip*"], extensions=parse_extensions(["txt,CSV"]))
    items, _ = collect_items(expand_inputs([src]), selection=sel)
    assert sorted(i.source_path.name for i in items) == ["a.txt", "b.csv"]

    sel = Selection(include=["sub/*"])
    items, _ = collect_items(expand_inputs([src]), selection=sel)
    assert sorted(i.source_path.name for i in items) == ["b.csv", "skip.txt"]


def test_output_dir_inside_source_is_excluded(tmp_path):
    src = _tree(tmp_path)
    vault = src / "vault"
    vault.mkdir()
    (vault / "old.md").write_text("x", encoding="utf-8")
    items, _ = collect_items(expand_inputs([src]), exclude_dirs={vault})
    assert all("vault" not in i.source_path.parts for i in items)


def test_drawing_mode_applied(tmp_path):
    src = _tree(tmp_path)
    items, _ = collect_items(expand_inputs([src]), drawing_mode=DrawingMode.SKIP)
    assert all(i.drawing_mode == DrawingMode.SKIP for i in items)


def test_common_base_requires_inputs():
    with pytest.raises(InputError):
        common_base([])


# ------------------------------------------------------------- settings ---

def test_gui_settings_mapping():
    raw = {
        "source_dir": "C:/docs", "output_dir": "C:/vault", "ocr_lang": "pol",
        "copy_originals": "true", "extract_images": "false", "drawing_mode": "1",
        "update_mode": "2", "generate_moc": "true", "tags": "a, b",
        "custom_attr_key_0": "projekt", "custom_attr_val_0": "X",
        "folder_tags_enabled": "true", "folder_tags_depth": "2",
        "title_dot_replace_enabled": "true", "title_dot_replace_char": "-",
        "ai_preset_index": "3", "ai_endpoint": "http://localhost:1234/v1",
        "ai_model": "m", "ai_tags": "true", "ai_summary": "false",
        "ai_max_chars": "1000", "ai_tag_mode_index": "1",
    }
    o = settings_to_options(raw)
    assert o["source"] == "C:/docs" and o["output"] == "C:/vault"
    assert o["copy_originals"] is True and o["extract_images"] is False
    assert o["drawing_mode"] == "right_side" and o["update_mode"] == "skip"
    assert o["moc"] is True and o["folder_tags"] is True and o["folder_tags_depth"] == 2
    assert o["title_dot_replacement"] == "-"
    assert o["attrs"] == {"projekt": "X"}
    assert o["ai_preset"] == "lmstudio" and o["ai_tag_mode"] == "restrict"
    assert o["ai_auto_tags"] is True and o["ai_auto_summary"] is False
    assert o["ai_max_chars"] == 1000
    assert "source" not in settings_to_options(raw, include_paths=False)


def test_pick_chat_model_skips_embeddings():
    assert pick_chat_model(["nomic-embed-text", "qwen3:8b"]) == "qwen3:8b"
    assert pick_chat_model(["a", "b"], preferred="b") == "b"
    assert pick_chat_model([]) == ""


# ------------------------------------------------------------------ CLI ---

def _cli(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(ROOT / "cli.py"), *map(str, args)],
        capture_output=True, text=True, encoding="utf-8", cwd=cwd,
        env={**__import__("os").environ, "ALLTOMD_LOG_DIR": str(cwd or ROOT)},
    )


def test_cli_json_report(tmp_path):
    src = _tree(tmp_path)
    vault = tmp_path / "vault"
    r = _cli(src, tmp_path / "other" / "c.html", "-o", vault,
             "--exclude", "skip*", "--attr", "k=v", "--json", cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["status"] == "ok"
    assert data["counts"]["ok"] == 3
    assert {Path(f["output"]).name for f in data["files"]} == {"a.md", "b.md", "c.md"}
    assert (vault / "src" / "sub" / "b.md").exists()
    assert 'k: "v"' in (vault / "src" / "a.md").read_text(encoding="utf-8")


def test_cli_stdout_without_output_leaves_no_vault(tmp_path):
    src = _tree(tmp_path)
    r = _cli(src / "a.txt", "--stdout", "--json", cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    f = data["files"][0]
    assert "Note A body text." in f["content"] and f["output"] is None
    assert data["output"] is None


def test_cli_dry_run_writes_nothing(tmp_path):
    src = _tree(tmp_path)
    r = _cli(src, "-o", tmp_path / "vault", "--dry-run", "--json", cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["total"] == 3
    assert not (tmp_path / "vault").exists()


def test_cli_bad_input_exit_code(tmp_path):
    r = _cli(tmp_path / "missing", "-o", tmp_path / "v", "--json", cwd=tmp_path)
    assert r.returncode == 1
    assert json.loads(r.stdout)["status"] == "error"


def test_cli_ai_skipped_when_endpoint_unreachable(tmp_path):
    src = _tree(tmp_path)
    # Port 9 (discard) — nothing listens, connection is refused fast.
    args = [src / "a.txt", "-o", tmp_path / "v", "--ai-tags",
            "--ai-endpoint", "http://127.0.0.1:9/v1", "--ai-model", "m", "--json"]
    r = _cli(*args, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["ai"]["status"] == "skipped"

    r = _cli(*args, "--ai-required", cwd=tmp_path)
    assert r.returncode == 3


def test_cli_ai_enabled_with_local_compatible_server(tmp_path):
    """Fake OpenAI-compatible server: model picked from /v1/models, summary written."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, obj):
            body = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._send({"data": [{"id": "nomic-embed-text"}, {"id": "tiny-chat"}]})

        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert req["model"] == "tiny-chat"
            self._send({"choices": [{"message": {"content": "Krótkie podsumowanie."}}]})

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        src = tmp_path / "src"
        src.mkdir()
        (src / "a.txt").write_text("This document is long enough to be summarised by AI.",
                                   encoding="utf-8")
        r = _cli(src, "-o", tmp_path / "v", "--ai-summary",
                 "--ai-endpoint", f"http://127.0.0.1:{srv.server_port}/v1", "--json",
                 cwd=tmp_path)
        assert r.returncode == 0, r.stderr
        data = json.loads(r.stdout)
        assert data["ai"]["status"] == "enabled" and data["ai"]["model"] == "tiny-chat"
        assert data["files"][0]["summary"] == "Krótkie podsumowanie."
    finally:
        srv.shutdown()
