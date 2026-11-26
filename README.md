# chat-app

A terminal chat app for a local model (default: **Inkling 2 Mini** on Ollama) that searches the web
on its own when a question needs it.

The model is given two tools, `web_search` and `fetch_url`. It decides when to call them: questions
about current events, prices, releases or facts it is unsure of trigger a search; math, coding and
general knowledge do not. Search uses DuckDuckGo through the `ddgs` package, so there is no API key,
no account and no Ollama web-search quota (the source of `search API error (status 402)`).

## Setup

```powershell
cd C:\Users\mclau\source\repos\chat_app
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
```

### Ollama (default)

Ollama stores models in `D:\ollama_storage` (`OLLAMA_MODELS`). The model must show up in
`ollama list` as `inkling-2-mini`. Ollama starts automatically on Windows; otherwise run `ollama serve`.

### LM Studio

LM Studio reads the model from `D:\models\lmstudio-community\Inkling-2-Mini-GGUF\`. Start the server
and load the model (or use the **Developer** tab in the LM Studio app), then point the app at it:

```powershell
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" server start
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" load thinkingmachines/inkling-2-mini --yes
chat-app --backend lmstudio
```

To make LM Studio the default, set `CHAT_APP_BACKEND=lmstudio`. Both servers can hold the model in
GPU memory at once, so stop the other one first if memory is tight (`ollama stop inkling-2-mini`
or `lms unload --all`).

## Usage

```powershell
chat-app                                   # interactive chat
chat-app "What's the latest Ollama release?"   # one question, then exit
chat-app --no-web                          # never search
python -m chat_app                         # same as chat-app
```

In the chat: `/web on|off`, `/clear`, `/help`, `/exit`. Tool activity is shown in dim text, e.g.
`[searching: ollama latest release]`.

| Flag | Environment variable | Default |
|------|----------------------|---------|
| `--backend` | `CHAT_APP_BACKEND` | `ollama` |
| `--model` | `CHAT_APP_MODEL` | `inkling-2-mini` (Ollama), `thinkingmachines/inkling-2-mini` (LM Studio) |
| `--base-url` | `CHAT_APP_BASE_URL` | `http://localhost:11434/v1` (Ollama), `http://localhost:1234/v1` (LM Studio) |
| `--temperature` | `CHAT_APP_TEMPERATURE` | `0.7` |
| `--max-results` | `CHAT_APP_MAX_RESULTS` | `5` |

## Layout

| Module | Purpose |
|--------|---------|
| `chat_app/cli.py` | Arguments, interactive loop, output |
| `chat_app/agent.py` | Conversation state and the streaming tool-calling loop |
| `chat_app/tools.py` | Tool schemas and dispatcher |
| `chat_app/web.py` | DuckDuckGo search and page-to-text fetching |
| `chat_app/config.py` | Settings resolution |

## Tests

```powershell
pytest
```
