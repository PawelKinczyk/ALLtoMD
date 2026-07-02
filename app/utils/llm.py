"""Lightweight LLM client for OpenAI-compatible APIs (OpenAI, Ollama, LM Studio, etc.).

Uses only stdlib (urllib + json) — no extra dependencies.
"""

from __future__ import annotations

import json
import urllib.request
import urllib.error
from pathlib import Path


class LLMClient:
    """Talks to any OpenAI-compatible /chat/completions endpoint."""

    def __init__(
        self,
        endpoint: str,
        api_key: str = "",
        model: str = "gpt-4o",
        timeout_s: int = 120,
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
        raw = self._chat(prompt, content)
        return self._parse_tag_response(raw)

    def generate_summary(self, content: str) -> str:
        """Ask the model for a 2-3 sentence summary in the document's language."""
        prompt = (
            "You are a document summarizer. Read the following document and write "
            "a concise 2-3 sentence summary in the same language as the document. "
            "Return ONLY the summary text. No markdown, no prefixes, no labels."
        )
        return self._chat(prompt, content).strip()

    # ------------------------------------------------------------------ #
    #  Internal
    # ------------------------------------------------------------------ #

    def _chat(self, system_prompt: str, user_content: str) -> str:
        """Send a chat completion request. Returns the assistant's message text."""
        # Truncate content to avoid huge token costs (rough ~32k chars ≈ 8k tokens)
        truncated = user_content[:32_000]

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": truncated},
            ],
            "temperature": 0.3,
            "max_tokens": 512,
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

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"LLM API HTTP {e.code}: {e.reason}")
        except urllib.error.URLError as e:
            raise RuntimeError(f"LLM API connection error: {e.reason}")
        except Exception as e:
            raise RuntimeError(f"LLM API error: {e}")

        return body["choices"][0]["message"]["content"]

    @staticmethod
    def _parse_tag_response(raw: str) -> list[str]:
        """Try to extract a JSON array from the model's response."""
        raw = raw.strip()
        # Sometimes models wrap the JSON in markdown fences
        if raw.startswith("```"):
            lines = raw.splitlines()
            raw = "\n".join(lines[1:]) if len(lines) > 1 else raw
            if raw.endswith("```"):
                raw = raw[:-3]
        try:
            tags = json.loads(raw)
            if isinstance(tags, list):
                return [t for t in tags if isinstance(t, str) and t.strip()]
        except json.JSONDecodeError:
            pass
        # Fallback: split on commas
        return [t.strip().strip('"').strip("'") for t in raw.split(",") if t.strip()]
