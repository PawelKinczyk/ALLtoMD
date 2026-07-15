"""Test LLMClient._parse_tag_response — robust JSON parsing."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.llm import LLMClient


def make_client():
    """Create a dummy LLMClient — parsing is independent of endpoint."""
    return LLMClient(endpoint="http://localhost", api_key="x", model="x", max_chars=1000)


class TestParseTagResponse:
    def test_clean_json(self):
        client = make_client()
        tags = client._parse_tag_response('["tag1", "tag2", "tag3"]')
        assert tags == ["tag1", "tag2", "tag3"]

    def test_markdown_fence(self):
        client = make_client()
        tags = client._parse_tag_response('```json\n["alpha", "beta"]\n```')
        assert tags == ["alpha", "beta"]

    def test_fallback_csv(self):
        client = make_client()
        tags = client._parse_tag_response("tag1, tag2,   tag3")
        assert tags == ["tag1", "tag2", "tag3"]

    def test_empty(self):
        client = make_client()
        tags = client._parse_tag_response("")
        assert tags == []

    def test_invalid_json_not_csv(self):
        client = make_client()
        tags = client._parse_tag_response("this is not json")
        # Should not crash — returns [] or fallback
        assert isinstance(tags, list)
