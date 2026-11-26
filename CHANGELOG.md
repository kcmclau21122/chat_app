# Changelog

Versions use `MAJOR.MINOR.PATCH`: major for significant changes, minor for enhancements, patch for bug fixes.

## [1.1.0] - 2026-11-26

### Added
- `--backend lmstudio` defaults to LM Studio's model id `thinkingmachines/inkling-2-mini`.
- `[thinking...]` status while a reasoning model thinks.

### Changed
- Up to 6 tool rounds per question (was 4).
- A failed DuckDuckGo search is retried once.

### Fixed
- Blank answers on LM Studio: when the tool budget ran out, or the model stopped after reasoning
  without replying, nothing was printed. The model is now told to answer with what it has, and a
  notice is shown if it still returns nothing.
- Piped input starting with a UTF-8 BOM (PowerShell) was not recognized as a `/command`.

## [1.0.0] - 2026-11-26

### Added
- Terminal chat with streaming output for local models served by Ollama or LM Studio
  (OpenAI-compatible API), defaulting to `inkling-2-mini` on Ollama.
- Model-driven web access through tool calling: `web_search` (DuckDuckGo via `ddgs`, no API
  key or paid plan) and `fetch_url` (reads page text). The model searches only when a question
  needs current or uncertain information.
- `/web on|off`, `/clear`, `/help`, `/exit` commands, a one-shot mode (`chat-app "question"`),
  and configuration via CLI flags or `CHAT_APP_*` environment variables.
