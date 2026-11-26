"""Runtime settings, resolved from CLI arguments, then environment variables, then defaults."""

import os
from dataclasses import dataclass

# Both servers expose an OpenAI-compatible API, so one client works for either.
BACKEND_URLS = {
    "ollama": "http://localhost:11434/v1",
    "lmstudio": "http://localhost:1234/v1",
}
DEFAULT_BACKEND = "ollama"
# Each server names the same Inkling 2 Mini model differently.
DEFAULT_MODELS = {
    "ollama": "inkling-2-mini",
    "lmstudio": "thinkingmachines/inkling-2-mini",
}


@dataclass(frozen=True)
class Settings:
    """Everything the chat session needs to talk to the model and the web."""

    backend: str
    base_url: str
    model: str
    api_key: str = "local"  # Local servers ignore the key, but the client requires one.
    temperature: float = 0.7
    web_enabled: bool = True
    max_tool_rounds: int = 6
    max_search_results: int = 5
    max_page_chars: int = 8000


def resolve_settings(
    backend: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    temperature: float | None = None,
    web_enabled: bool = True,
    max_search_results: int | None = None,
) -> Settings:
    """Build Settings, letting explicit arguments override CHAT_APP_* environment variables."""
    backend = (backend or os.environ.get("CHAT_APP_BACKEND") or DEFAULT_BACKEND).lower()
    if backend not in BACKEND_URLS:
        raise ValueError(f"Unknown backend {backend!r}; choose one of {sorted(BACKEND_URLS)}")

    return Settings(
        backend=backend,
        base_url=base_url or os.environ.get("CHAT_APP_BASE_URL") or BACKEND_URLS[backend],
        model=model or os.environ.get("CHAT_APP_MODEL") or DEFAULT_MODELS[backend],
        temperature=temperature if temperature is not None
        else float(os.environ.get("CHAT_APP_TEMPERATURE", "0.7")),
        web_enabled=web_enabled,
        max_search_results=max_search_results or int(os.environ.get("CHAT_APP_MAX_RESULTS", "5")),
    )
