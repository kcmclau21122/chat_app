"""Free web access for the model: DuckDuckGo search (no API key) and plain-text page fetching."""

import time
from html.parser import HTMLParser

import httpx
from ddgs import DDGS

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) local-chat-app"
_SKIP_TAGS = {"script", "style", "noscript", "svg", "head", "nav", "footer", "form", "iframe"}
_BLOCK_TAGS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article"}


def web_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
    """Search the web and return [{title, url, snippet}, ...]. Retries once on a transient failure."""
    try:
        raw = DDGS().text(query, max_results=max_results) or []
    except Exception:  # pylint: disable=broad-exception-caught
        time.sleep(1.5)  # DuckDuckGo occasionally rate-limits; one retry usually succeeds.
        raw = DDGS().text(query, max_results=max_results) or []
    return [
        {"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")}
        for r in raw
    ]


class _TextExtractor(HTMLParser):
    """Collects visible text, dropping scripts, styles and page chrome."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP_TAGS:
            self._skip_depth += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in _SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    """Convert HTML to readable text with collapsed whitespace."""
    parser = _TextExtractor()
    parser.feed(html)
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)


def fetch_url(url: str, max_chars: int = 8000) -> dict[str, str]:
    """Download a page and return its readable text, truncated to max_chars."""
    if not url.startswith(("http://", "https://")):
        raise ValueError("Only http(s) URLs can be fetched")
    response = httpx.get(url, headers={"User-Agent": USER_AGENT}, timeout=20, follow_redirects=True)
    response.raise_for_status()
    content_type = response.headers.get("content-type", "")
    text = html_to_text(response.text) if "html" in content_type else response.text
    truncated = len(text) > max_chars
    return {
        "url": str(response.url),
        "content": text[:max_chars] + ("\n[...truncated]" if truncated else ""),
    }
