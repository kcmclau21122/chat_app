"""Tool definitions offered to the model and the dispatcher that runs them."""

import json

from chat_app import web
from chat_app.config import Settings

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Search the web. Use for current events, recent or changing facts (prices, "
                "releases, scores, weather, schedules), anything after your training data, "
                "or facts you are unsure of."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "A concise search engine query."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": (
                "Read the text of a web page. Use when search snippets are not detailed "
                "enough to answer, typically on a URL returned by web_search."
            ),
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "Full http(s) URL."}},
                "required": ["url"],
            },
        },
    },
]


def run_tool(name: str, arguments: str, settings: Settings) -> str:
    """Execute a tool call and return a JSON string for the model. Errors are returned, not raised."""
    try:
        args = json.loads(arguments) if arguments else {}
        if name == "web_search":
            result = web.web_search(args["query"], settings.max_search_results)
            if not result:
                result = {"results": [], "note": "No results. Try a different query."}
        elif name == "fetch_url":
            result = web.fetch_url(args["url"], settings.max_page_chars)
        else:
            result = {"error": f"Unknown tool {name!r}"}
    except Exception as exc:  # pylint: disable=broad-exception-caught
        # Feed failures back so the model can retry or answer without the web.
        result = {"error": f"{type(exc).__name__}: {exc}"}
    return json.dumps(result, ensure_ascii=False)
