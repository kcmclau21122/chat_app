"""Terminal front end: interactive chat, or a single question passed on the command line."""

import argparse
import json
import sys

from openai import APIConnectionError, APIStatusError, OpenAI

from chat_app import __version__
from chat_app.agent import ChatSession, TextDelta, Thinking, ToolCall
from chat_app.config import BACKEND_URLS, resolve_settings

DIM, RESET = "\033[2m", "\033[0m"
HELP = """Commands:
  /web on|off   enable or disable web search
  /clear        start a new conversation
  /help         show this help
  /exit         quit"""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        prog="chat-app", description="Chat with a local model; it searches the web when needed.")
    parser.add_argument("question", nargs="*", help="ask one question and exit")
    parser.add_argument("--backend", choices=sorted(BACKEND_URLS), help="default: ollama")
    parser.add_argument("--model", help="model name on the server (default: Inkling 2 Mini's "
                        "name on the chosen backend)")
    parser.add_argument("--base-url", help="override the server's OpenAI-compatible URL")
    parser.add_argument("--temperature", type=float)
    parser.add_argument("--max-results", type=int, help="search results per query (default: 5)")
    parser.add_argument("--no-web", action="store_true", help="disable web search")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser.parse_args(argv)


def describe_tool(call: ToolCall) -> str:
    """One-line status for a tool call, e.g. 'searching: ollama release'."""
    try:
        args = json.loads(call.arguments or "{}")
    except json.JSONDecodeError:
        args = {}
    if call.name == "web_search":
        return f"searching: {args.get('query', '')}"
    if call.name == "fetch_url":
        return f"reading: {args.get('url', '')}"
    return f"{call.name}: {call.arguments}"


def answer(session: ChatSession, question: str) -> None:
    """Stream one answer to stdout, showing tool activity in dim text."""
    at_line_start = True
    for event in session.ask(question):
        if isinstance(event, (ToolCall, Thinking)):
            status = describe_tool(event) if isinstance(event, ToolCall) else "thinking..."
            prefix = "" if at_line_start else "\n"
            print(f"{prefix}{DIM}[{status}]{RESET}", flush=True)
            at_line_start = True
        elif isinstance(event, TextDelta):
            print(event.text, end="", flush=True)
            at_line_start = event.text.endswith("\n")
    print()


def handle_command(session: ChatSession, line: str) -> bool:
    """Run a /command. Returns False when the user wants to quit."""
    cmd, _, arg = line.partition(" ")
    if cmd in ("/exit", "/quit"):
        return False
    if cmd == "/clear":
        session.reset()
        print("Conversation cleared.")
    elif cmd == "/web" and arg.strip() in ("on", "off"):
        session.set_web(arg.strip() == "on")
        print(f"Web search {'enabled' if session.web_enabled else 'disabled'}.")
    else:
        print(HELP)
    return True


def safe_answer(session: ChatSession, question: str) -> bool:
    """Answer, turning server errors into readable messages. Returns True on success."""
    try:
        answer(session, question)
        return True
    except APIConnectionError:
        print(f"\nCannot reach {session.settings.backend} at {session.settings.base_url}. "
              "Is the server running?", file=sys.stderr)
    except APIStatusError as exc:
        print(f"\nServer error {exc.status_code}: {exc.message}\n"
              f"Check that model '{session.settings.model}' is available "
              f"(Ollama: `ollama list`; LM Studio: load it and start the server).", file=sys.stderr)
    # A failed turn leaves a dangling user message; drop it so the next turn is clean.
    if session.messages and session.messages[-1]["role"] == "user":
        session.messages.pop()
    return False


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = parse_args(argv)
    settings = resolve_settings(
        backend=args.backend, model=args.model, base_url=args.base_url,
        temperature=args.temperature, web_enabled=not args.no_web,
        max_search_results=args.max_results,
    )
    client = OpenAI(base_url=settings.base_url, api_key=settings.api_key)
    session = ChatSession(client, settings)

    if args.question:
        return 0 if safe_answer(session, " ".join(args.question)) else 1

    web_state = "on" if settings.web_enabled else "off"
    print(f"chat-app {__version__} | {settings.backend} | {settings.model} | web search {web_state}")
    print("Type /help for commands.\n")
    while True:
        try:
            # Piped input from PowerShell can start with a UTF-8 BOM.
            line = input("you> ").lstrip("﻿").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        if line.startswith("/"):
            if not handle_command(session, line):
                return 0
            continue
        print("ai> ", end="", flush=True)
        try:
            safe_answer(session, line)
        except KeyboardInterrupt:
            print("\n[interrupted]")
        print()


if __name__ == "__main__":
    sys.exit(main())
