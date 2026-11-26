# Changelog

Versions use `MAJOR.MINOR.PATCH`: major for significant changes, minor for enhancements, patch for bug fixes.

## [1.0.0] - 2026-11-26

### Added
- Terminal chat with streaming output for local models served by Ollama or LM Studio
  (OpenAI-compatible API), defaulting to `inkling-2-mini` on Ollama.
- Model-driven web access through tool calling: `web_search` (DuckDuckGo via `ddgs`, no API
  key or paid plan) and `fetch_url` (reads page text). The model searches only when a question
  needs current or uncertain information.
- `/web on|off`, `/clear`, `/help`, `/exit` commands, a one-shot mode (`chat-app "question"`),
  and configuration via CLI flags or `CHAT_APP_*` environment variables.
