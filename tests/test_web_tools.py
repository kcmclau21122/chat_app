"""Tests for web helpers and the tool dispatcher (no network)."""

import json

from chat_app import tools, web
from chat_app.config import resolve_settings

SETTINGS = resolve_settings(backend="ollama")


def test_html_to_text_drops_scripts_and_collapses_whitespace():
    html = "<html><head><title>t</title></head><body><script>x()</script>" \
           "<p>Hello   <b>world</b></p><div>Second</div></body></html>"
    assert web.html_to_text(html) == "Hello world\nSecond"


def test_web_search_maps_result_fields(monkeypatch):
    class FakeDDGS:
        def text(self, query, max_results):
            assert (query, max_results) == ("q", 3)
            return [{"title": "T", "href": "https://x", "body": "B"}]

    monkeypatch.setattr(web, "DDGS", FakeDDGS)
    assert web.web_search("q", 3) == [{"title": "T", "url": "https://x", "snippet": "B"}]


def test_run_tool_returns_errors_as_json(monkeypatch):
    def boom(*_):
        raise RuntimeError("offline")

    monkeypatch.setattr(web, "web_search", boom)
    out = json.loads(tools.run_tool("web_search", '{"query": "q"}', SETTINGS))
    assert out == {"error": "RuntimeError: offline"}


def test_run_tool_rejects_non_http_urls():
    out = json.loads(tools.run_tool("fetch_url", '{"url": "file:///etc/passwd"}', SETTINGS))
    assert "Only http(s)" in out["error"]


def test_run_tool_unknown_name():
    assert "Unknown tool" in json.loads(tools.run_tool("nope", "{}", SETTINGS))["error"]
