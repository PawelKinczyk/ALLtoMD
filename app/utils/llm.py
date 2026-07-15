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

    def generate_tags(self, content: str, max_tags: int = 7) -> list[str]:
        """Ask the model to suggest tags for a document.  Returns a list of tag strings."""
        prompt = (
            "You are a document tagger. Read the following document and suggest "
            f"{max_tags} or fewer relevant, concise tags that describe its content. "
            "Prefer the document's language (Polish or English). "
            "Return ONLY a JSON array of strings, e.g. [\"faktura\", \"2024\", \"umowa\"]. "
            "No explanation, no markdown — just the JSON array."
        )
        raw = self._chat(prompt, content, max_tokens=128)
        return self._parse_tag_response(raw)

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
        text = re.sub(r'^(summary|podsumowanie)\s*:\s*', '', text, flags=re.IGNORECASE)
        return text.strip()

    # ------------------------------------------------------------------ #
    #  Internal
    # ------------------------------------------------------------------ #

    def _chat(self, system_prompt: str, user_content: str, max_tokens: int = 512) -> str:
        """Send a chat completion request. Returns the assistant's message text.

        Serialised via a class-level lock so that local models aren't swamped
        by concurrent requests from multiple converter threads.
        """
        # Truncate content to respect the configured context window.
        truncated = user_content[:self.max_chars] if self.max_chars > 0 else user_content

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": truncated},
            ],
            "temperature": 0.3,
            "max_tokens": max_tokens,
        }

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
    def _parse_tag_response(raw: str) -> list[str]:
        """Try to extract a JSON array from the model's response.

        Handles messy model output: escape characters, markdown fences,
        truncated JSON, and plain comma-separated fallback.
        """
        if not raw:
            return []

        # Strip escape characters and control chars that some models emit
        raw = raw.strip()
        raw = re.sub(r'\x1b\[?[0-9;]*[a-zA-Z]', '', raw)   # ANSI escape sequences
        raw = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', raw)  # other control chars
        raw = raw.strip()

        if not raw:
            return []

        # Sometimes models wrap the JSON in markdown fences
        if raw.startswith("```"):
            lines = raw.splitlines()
            raw = "\n".join(lines[1:]) if len(lines) > 1 else raw
            if raw.endswith("```"):
                raw = raw[:-3]

        raw = raw.strip()

        # Try valid JSON first
        try:
            tags = json.loads(raw)
            if isinstance(tags, list):
                return [t for t in tags if isinstance(t, str) and t.strip()]
            # If it's a dict/object, it's not a tag list — return empty
            if isinstance(tags, dict):
                return []
        except json.JSONDecodeError:
            pass

        # Try to salvage truncated JSON like ["tag1", "tag2", "tag3
        # by closing it and parsing
        if raw.startswith("[") and not raw.endswith("]"):
            salvaged = raw + '"]'
            try:
                tags = json.loads(salvaged)
                if isinstance(tags, list):
                    return [t for t in tags if isinstance(t, str) and t.strip()]
            except json.JSONDecodeError:
                pass

        # Last resort: split on commas, strip quotes and whitespace
        parts = raw.strip("[]").split(",")
        result = []
        for p in parts:
            p = p.strip().strip('"').strip("'").strip()
            if p and len(p) >= 2:  # ignore single-character garbage
                result.append(p)

        return result
