"""Chat session: streams model output and runs web tools whenever the model asks for them."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

from chat_app.config import Settings
from chat_app.tools import TOOL_SCHEMAS, run_tool

_BASE_PROMPT = "You are a helpful assistant running locally on the user's computer. Today is {today}."
_WEB_PROMPT = """
You can use web_search and fetch_url tools.
- Search when the question depends on current or recent information (news, prices, releases,
  sports, weather, people's current roles), on facts after your training data, or on details
  you are not confident about.
- Do NOT search for general knowledge, reasoning, math, coding or writing you can do yourself.
- After searching, answer from the results and cite sources as markdown links.
- If the tools fail, say so and answer from your own knowledge with a caveat."""
# Sent (but not stored) when the model must stop researching and reply.
_ANSWER_NOW = ("You cannot call any more tools. Answer my last question now in your reply, "
               "using the information gathered above. Cite sources if you used any.")
_EMPTY_ANSWER = "[The model returned no answer. Try rephrasing the question.]"


@dataclass(frozen=True)
class TextDelta:
    """A chunk of the model's answer."""

    text: str


@dataclass(frozen=True)
class Thinking:
    """The model started reasoning (emitted once per model response)."""


@dataclass(frozen=True)
class ToolCall:
    """The model decided to call a tool."""

    name: str
    arguments: str


def system_prompt(web_enabled: bool) -> str:
    """Build the system prompt, including tool guidance only when web access is on."""
    prompt = _BASE_PROMPT.format(today=date.today().strftime("%A, %B %d, %Y"))
    return prompt + _WEB_PROMPT if web_enabled else prompt


class ChatSession:
    """A multi-turn conversation with an OpenAI-compatible chat client."""

    def __init__(self, client, settings: Settings) -> None:
        self.client = client
        self.settings = settings
        self.web_enabled = settings.web_enabled
        self.messages: list[dict] = []
        self.reset()

    def reset(self) -> None:
        """Forget the conversation and start over."""
        self.messages = [{"role": "system", "content": system_prompt(self.web_enabled)}]

    def set_web(self, enabled: bool) -> None:
        """Turn web tools on or off for the rest of the conversation."""
        self.web_enabled = enabled
        self.messages[0] = {"role": "system", "content": system_prompt(enabled)}

    def ask(self, question: str) -> Iterator[TextDelta | Thinking | ToolCall]:
        """Send a user message and yield answer text and tool activity as it happens."""
        self.messages.append({"role": "user", "content": question})
        max_rounds = self.settings.max_tool_rounds if self.web_enabled else 0

        for round_no in range(max_rounds + 1):
            # On the final round tools are withheld and the model is told to answer.
            last_round = round_no == max_rounds
            content, calls = yield from self._stream_turn(
                offer_tools=not last_round, answer_now=last_round and round_no > 0)
            if not content and not calls:
                # Reasoning models sometimes stop after thinking without replying; ask once more.
                content, calls = yield from self._stream_turn(offer_tools=False, answer_now=True)
                if not content:
                    content = _EMPTY_ANSWER
                    yield TextDelta(content)

            message: dict = {"role": "assistant", "content": content}
            if calls:
                message["tool_calls"] = [
                    {"id": c["id"], "type": "function",
                     "function": {"name": c["name"], "arguments": c["arguments"]}}
                    for c in calls
                ]
            self.messages.append(message)
            if not calls:
                return

            for call in calls:
                yield ToolCall(call["name"], call["arguments"])
                result = run_tool(call["name"], call["arguments"], self.settings)
                self.messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

    def _stream_turn(self, offer_tools: bool, answer_now: bool = False):
        """Stream one model response. Yields events; returns (content, tool_calls)."""
        messages = self.messages
        if answer_now:
            messages = messages + [{"role": "user", "content": _ANSWER_NOW}]
        request: dict = {
            "model": self.settings.model,
            "messages": messages,
            "temperature": self.settings.temperature,
            "stream": True,
        }
        if offer_tools:
            request["tools"] = TOOL_SCHEMAS

        text_parts: list[str] = []
        calls: dict[int, dict] = {}
        thinking_shown = False
        for chunk in self.client.chat.completions.create(**request):
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            # LM Studio sends reasoning_content; Ollama sends reasoning.
            reasoning = getattr(delta, "reasoning_content", None) or getattr(delta, "reasoning", None)
            if reasoning and not thinking_shown:
                thinking_shown = True
                yield Thinking()
            if delta.content:
                text_parts.append(delta.content)
                yield TextDelta(delta.content)
            for tc in delta.tool_calls or []:
                _merge_tool_call_delta(calls, tc)

        if not offer_tools:
            calls = {}  # Ignore stray tool calls when none were offered.
        ordered = [calls[i] for i in sorted(calls)]
        for n, call in enumerate(ordered):
            call["id"] = call["id"] or f"call_{len(self.messages)}_{n}"
        return "".join(text_parts), ordered


def _merge_tool_call_delta(calls: dict[int, dict], tc) -> None:
    """Accumulate a streamed tool-call fragment; arguments may arrive in pieces."""
    index = tc.index
    if index is None:  # Some servers omit the index; a new id means a new call.
        index = len(calls) if (tc.id or not calls) else len(calls) - 1
    slot = calls.setdefault(index, {"id": "", "name": "", "arguments": ""})
    if tc.id:
        slot["id"] = tc.id
    if tc.function is not None:
        if tc.function.name:
            slot["name"] = tc.function.name
        if tc.function.arguments:
            slot["arguments"] += tc.function.arguments
