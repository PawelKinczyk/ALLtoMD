"""Lightweight LLM client for OpenAI-compatible APIs (OpenAI, Ollama, LM Studio, etc.).

Uses only stdlib (urllib + json) — no extra dependencies.
"""

from __future__ import annotations

import json
import re
import threading
import urllib.request
import urllib.error
from pathlib import Path


# Service presets shared by the GUI (setup tab combo) and the CLI (--ai-preset).
AI_PRESETS: dict[str, dict[str, str]] = {
    "openai":   {"endpoint": "https://api.openai.com/v1", "model": "gpt-4o"},
    "ollama":   {"endpoint": "http://localhost:11434/v1", "model": "llama3"},
    "lmstudio": {"endpoint": "http://localhost:1234/v1", "model": "local-model"},
    "custom":   {"endpoint": "", "model": ""},
}

# Local servers probed by --ai-preset auto, in priority order.
LOCAL_PRESETS = ("ollama", "lmstudio")

# Substrings that mark a model as non-chat (embeddings, rerankers, speech…).
_NON_CHAT_MARKERS = ("embed", "rerank", "whisper", "tts", "clip", "bge-", "nomic")


def _models_url(endpoint: str) -> str:
    base = endpoint.rstrip("/")
    if base.endswith("/chat/completions"):
        base = base[: -len("/chat/completions")]
    if not base.endswith("/v1"):
        base += "/v1"
    return base + "/models"


def list_models(endpoint: str, api_key: str = "", timeout_s: float = 2.0) -> list[str]:
    """Return model ids served by an OpenAI-compatible endpoint (GET /v1/models).

    Raises RuntimeError when the server is unreachable or answers with an error,
    so callers can tell "no server" apart from "server with no models".
    """
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    req = urllib.request.Request(_models_url(endpoint), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.reason}")
    except Exception as e:  # URLError, timeout, bad JSON
        raise RuntimeError(f"unreachable: {getattr(e, 'reason', e)}")
    return [m.get("id", "") for m in body.get("data", []) if m.get("id")]


def pick_chat_model(models: list[str], preferred: str = "") -> str:
    """Choose a model: *preferred* if served, else the first chat-capable one."""
    if preferred and preferred in models:
        return preferred
    chat = [m for m in models if not any(x in m.lower() for x in _NON_CHAT_MARKERS)]
    return (chat or models or [""])[0]


def detect_local_llm(
    preferred_model: str = "", timeout_s: float = 1.5,
    presets: tuple[str, ...] = LOCAL_PRESETS,
) -> dict | None:
    """Probe local OpenAI-compatible servers (Ollama, LM Studio).

    Returns ``{"preset", "endpoint", "model", "models"}`` for the first server
    that answers with at least one model, or None when nothing is running.
    """
    for name in presets:
        endpoint = AI_PRESETS[name]["endpoint"]
        try:
            models = list_models(endpoint, timeout_s=timeout_s)
        except RuntimeError:
            continue
        if models:
            return {
                "preset": name,
                "endpoint": endpoint,
                "model": pick_chat_model(models, preferred_model),
                "models": models,
            }
    return None


class LLMClient:
    """Talks to any OpenAI-compatible /chat/completions endpoint.

    All public methods are protected by a class-level lock so that only one
    HTTP request is in flight at a time.  This avoids overwhelming local
    models (Ollama / LM Studio) that have limited KV-cache slots.
    """

    _lock = threading.Lock()

    def __init__(
        self,
        endpoint: str,
        api_key: str = "",
        model: str = "gpt-4o",
        timeout_s: int = 120,
        max_chars: int = 32_000,
    ):
        # Normalise: ensure endpoint ends with /chat/completions
        self.endpoint = endpoint.rstrip("/")
        if not self.endpoint.endswith("/chat/completions"):
            if self.endpoint.endswith("/v1"):
                self.endpoint += "/chat/completions"
            else:
                self.endpoint += "/v1/chat/completions"

        self.api_key = api_key
        self.model = model
        self.timeout_s = timeout_s
        self.max_chars = max_chars

    # ------------------------------------------------------------------ #
    #  Public API
    # ------------------------------------------------------------------ #

    def generate_tags(
        self,
        content: str,
        max_tags: int = 7,
        allowed_tags: list[str] | None = None,
        restrict: bool = False,
    ) -> list[str]:
        """Ask the model to suggest tags for a document.  Returns a list of tag strings.

        If ``allowed_tags`` is given, the model judges each one independently as
        applicable or not (a yes/no schema, not an open-ended pick-a-subset task —
        small/local models default to echoing most of a list when asked to freely
        select from it, but hold up much better on a per-item true/false judgment).
        ``restrict=True`` limits it to exactly ``allowed_tags``; with
        ``restrict=False`` it may also propose new tags on top of them.
        """
        if allowed_tags:
            return self._generate_tags_from_vocabulary(content, allowed_tags, restrict, max_tags)

        prompt = (
            "You are a document tagger. Read the following document and suggest "
            f"{max_tags} or fewer relevant, concise tags that describe its content. "
            "Prefer the document's language (Polish or English). "
            "Return ONLY a JSON object of the form {\"tags\": [...]}, "
            "e.g. {\"tags\": [\"faktura\", \"2024\", \"umowa\"]}. "
            "No explanation, no markdown."
        )
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "document_tags",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "tags": {
                            "type": "array",
                            "items": {"type": "string"},
                            "maxItems": max_tags,
                        },
                    },
                    "required": ["tags"],
                    "additionalProperties": False,
                },
            },
        }
        try:
            raw = self._chat(
                prompt, content, max_tokens=192, temperature=0.1,
                response_format=response_format,
            )
        except RuntimeError:
            raw = self._chat(prompt, content, max_tokens=192, temperature=0.1)

        return self._parse_tag_response(raw)

    def _generate_tags_from_vocabulary(
        self, content: str, allowed_tags: list[str], restrict: bool, max_tags: int,
    ) -> list[str]:
        """Judge each allowed tag independently (true/false), optionally plus
        new free-form tags. See generate_tags() for why this is a per-item
        judgment instead of an open pick-a-subset prompt."""
        tag_list_str = ", ".join(f'"{t}"' for t in allowed_tags)
        instructions = (
            "You are a document tagger. For EACH of the following candidate tags, "
            "judge INDEPENDENTLY whether it genuinely applies to the actual content "
            "of the document below: true if it clearly applies, false if it doesn't. "
            "Judge every tag on its own merits based on the document's content — "
            "most documents only match a few of them, sometimes none at all. "
            f"Candidate tags: [{tag_list_str}]."
        )

        properties: dict = {t: {"type": "boolean"} for t in allowed_tags}
        required = list(allowed_tags)

        if not restrict:
            instructions += (
                " You may also propose up to "
                f"{max_tags} new, relevant tags not in the candidate list, via "
                "\"new_tags\" — leave it empty if the candidates already cover the "
                "document well. Prefer the document's own language (e.g. Polish or "
                "English, whichever the document is written in) for any new tags."
            )
            properties["new_tags"] = {
                "type": "array",
                "items": {"type": "string"},
                "maxItems": max_tags,
            }
            required.append("new_tags")

        instructions += (
            " Return ONLY a JSON object with one boolean field per candidate tag"
            + (", plus \"new_tags\"" if not restrict else "")
            + ". No explanation, no markdown."
        )

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "tag_judgments",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                    "additionalProperties": False,
                },
            },
        }

        # One boolean field per candidate tag, plus room for new_tags — scale with
        # vocabulary size so a long "Tagi" list doesn't get its JSON truncated.
        max_tokens = min(1024, 64 + 12 * len(allowed_tags))

        try:
            raw = self._chat(
                instructions, content, max_tokens=max_tokens, temperature=0.1,
                response_format=response_format,
            )
        except RuntimeError:
            raw = self._chat(instructions, content, max_tokens=max_tokens, temperature=0.1)

        return self._parse_tag_judgments(raw, allowed_tags)

    def generate_summary(self, content: str) -> str:
        """Ask the model for a 2-3 sentence summary in the document's language."""
        prompt = (
            "You are a document summarizer. Read the following document and write "
            "a concise 2-3 sentence summary in the same language as the document. "
            "Return ONLY the summary text. No markdown, no prefixes, no labels."
        )
        raw = self._chat(prompt, content, max_tokens=256).strip()
        return self._strip_summary_leadin(raw)

    @staticmethod
    def _strip_summary_leadin(text: str) -> str:
        """Strip a leaked Markdown heading or "Summary:"/"Podsumowanie:" label
        some models prepend despite being told not to (e.g. "## Summary\n\n...",
        "Summary: ...")."""
        text = text.strip()
        text = re.sub(r'^#{1,6}\s*(summary|podsumowanie)\s*\n+', '', text, flags=re.IGNORECASE)
        text = re.sub(
            r'^\**\s*(summary|podsumowanie)\s*:?\s*\**\s*:?\s*',
            '', text, flags=re.IGNORECASE,
        )
        return text.strip()

    # ------------------------------------------------------------------ #
    #  Internal
    # ------------------------------------------------------------------ #

    def _chat(
        self, system_prompt: str, user_content: str, max_tokens: int = 512,
        temperature: float = 0.3, response_format: dict | None = None,
    ) -> str:
        """Send a chat completion request. Returns the assistant's message text.

        Serialised via a class-level lock so that local models aren't swamped
        by concurrent requests from multiple converter threads.

        ``response_format`` (OpenAI-style ``{"type": "json_schema", ...}``) asks
        the backend to grammar-constrain decoding to a schema. Not every
        OpenAI-compatible server supports it — callers should catch the
        RuntimeError this raises on rejection and retry without it.
        """
        # Truncate content to respect the configured context window.
        truncated = user_content[:self.max_chars] if self.max_chars > 0 else user_content

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": truncated},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format is not None:
            payload["response_format"] = response_format

        data = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        req = urllib.request.Request(
            self.endpoint, data=data, headers=headers, method="POST"
        )

        with LLMClient._lock:
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                # Try to read the error body for a more helpful message
                detail = ""
                try:
                    detail = e.read().decode("utf-8", errors="replace")[:500]
                except Exception:
                    pass
                msg = f"LLM API HTTP {e.code}: {e.reason}"
                if detail:
                    msg += f" — {detail}"
                raise RuntimeError(msg)
            except urllib.error.URLError as e:
                raise RuntimeError(f"LLM API connection error: {e.reason}")
            except Exception as e:
                raise RuntimeError(f"LLM API error: {e}")

        return body["choices"][0]["message"]["content"]

    @staticmethod
    def _clean_raw(raw: str) -> str:
        """Strip control/escape chars and markdown code fences some models emit
        around an otherwise-valid JSON response."""
        if not raw:
            return ""
        raw = raw.strip()
        raw = re.sub(r'\x1b\[?[0-9;]*[a-zA-Z]', '', raw)   # ANSI escape sequences
        raw = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', raw)  # other control chars
        raw = raw.strip()
        if raw.startswith("```"):
            lines = raw.splitlines()
            raw = "\n".join(lines[1:]) if len(lines) > 1 else raw
            if raw.endswith("```"):
                raw = raw[:-3]
        return raw.strip()

    @classmethod
    def _parse_tag_judgments(cls, raw: str, allowed_tags: list[str]) -> list[str]:
        """Parse the {tag1: bool, tag2: bool, ..., new_tags: [...]} response from
        _generate_tags_from_vocabulary()."""
        raw = cls._clean_raw(raw)
        if not raw:
            return []

        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                lookup = {t.lower(): t for t in allowed_tags}
                selected: list[str] = []
                for key, val in parsed.items():
                    if key == "new_tags":
                        if isinstance(val, list):
                            selected.extend(
                                v.strip() for v in val
                                if isinstance(v, str) and v.strip()
                            )
                        continue
                    if val is True and key.lower() in lookup:
                        selected.append(lookup[key.lower()])
                return selected
        except json.JSONDecodeError:
            pass

        # Malformed/truncated JSON — salvage "tag": true pairs directly.
        selected = []
        for m in re.finditer(r'"([^"]+)"\s*:\s*true', raw, flags=re.IGNORECASE):
            key = m.group(1)
            if key.lower() == "new_tags":
                continue
            match = next((t for t in allowed_tags if t.lower() == key.lower()), None)
            if match and match not in selected:
                selected.append(match)
        if selected:
            return selected

        # The model ignored the requested structure entirely and answered in
        # prose — salvage by checking whether it mentioned any allowed tag
        # literally.
        return [t for t in allowed_tags if t.lower() in raw.lower()]

    @classmethod
    def _parse_tag_response(cls, raw: str) -> list[str]:
        """Try to extract a tag list from the model's response.

        Handles the requested {"tags": [...]} object, a bare JSON array
        (older prompt shape / non-compliant models), markdown fences,
        truncated JSON, and plain comma-separated fallback.
        """
        raw = cls._clean_raw(raw)
        if not raw:
            return []

        # Try valid JSON first
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [t for t in parsed if isinstance(t, str) and t.strip()]
            if isinstance(parsed, dict):
                tags = parsed.get("tags")
                if isinstance(tags, list):
                    return [t for t in tags if isinstance(t, str) and t.strip()]
                return []
        except json.JSONDecodeError:
            pass

        # Malformed/truncated JSON (either shape) — salvage every quoted string,
        # skipping the "tags" key itself.
        quoted = re.findall(r'"([^"]*)"', raw)
        quoted = [q.strip() for q in quoted if q.strip() and q.strip().lower() != "tags"]
        if quoted:
            return quoted

        # Last resort: no quotes at all — split on commas
        parts = raw.strip("[]{}").split(",")
        result = []
        for p in parts:
            p = p.strip().strip('"').strip("'").strip()
            if p and len(p) >= 2:  # ignore single-character garbage
                result.append(p)

        return result
