"""Tests for the streaming tool-calling loop, using a scripted fake client."""

import json
from types import SimpleNamespace as NS

from chat_app import agent
from chat_app.agent import ChatSession, TextDelta, ToolCall
from chat_app.config import resolve_settings


def text_chunk(text):
    return NS(choices=[NS(delta=NS(content=text, tool_calls=None))])


def tool_chunk(index, call_id=None, name=None, arguments=None):
    tc = NS(index=index, id=call_id, function=NS(name=name, arguments=arguments))
    return NS(choices=[NS(delta=NS(content=None, tool_calls=[tc]))])


class FakeClient:
    """Returns one scripted stream per create() call and records each request."""

    def __init__(self, *streams):
        self.streams = list(streams)
        self.requests = []
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        return iter(self.streams.pop(0))


def make_session(client, web=True):
    return ChatSession(client, resolve_settings(backend="ollama", web_enabled=web))


def test_plain_answer_needs_no_tools():
    client = FakeClient([text_chunk("Hello"), text_chunk(" there")])
    events = list(make_session(client).ask("hi"))
    assert events == [TextDelta("Hello"), TextDelta(" there")]
    assert len(client.requests) == 1


def test_tool_call_runs_and_result_is_fed_back(monkeypatch):
    monkeypatch.setattr(agent, "run_tool", lambda name, args, settings: '[{"title": "r"}]')
    client = FakeClient(
        # Arguments split across chunks, as streaming servers do.
        [tool_chunk(0, "call_1", "web_search", '{"query": '), tool_chunk(0, None, None, '"news"}')],
        [text_chunk("Answer")],
    )
    session = make_session(client)
    events = list(session.ask("what's new?"))

    assert events == [ToolCall("web_search", '{"query": "news"}'), TextDelta("Answer")]
    second = client.requests[1]["messages"]
    assert second[-2]["tool_calls"][0]["function"]["arguments"] == '{"query": "news"}'
    assert second[-1] == {"role": "tool", "tool_call_id": "call_1", "content": '[{"title": "r"}]'}


def test_tools_withheld_when_web_disabled():
    client = FakeClient([text_chunk("ok")])
    list(make_session(client, web=False).ask("hi"))
    assert "tools" not in client.requests[0]


def test_final_round_forces_an_answer(monkeypatch):
    monkeypatch.setattr(agent, "run_tool", lambda *a: "[]")
    session = make_session(None)
    rounds = session.settings.max_tool_rounds
    session.client = FakeClient(
        *([tool_chunk(0, f"c{i}", "web_search", '{"query": "x"}')] for i in range(rounds)),
        [text_chunk("done")],
    )
    events = list(session.ask("loop?"))
    assert events[-1] == TextDelta("done")
    final = session.client.requests[-1]
    assert "tools" not in final
    assert final["messages"][-1] == {"role": "user", "content": agent._ANSWER_NOW}
    # The nudge is sent to the model but not kept in the conversation.
    assert agent._ANSWER_NOW not in [m["content"] for m in session.messages]


def test_empty_reply_is_retried_with_answer_now():
    client = FakeClient([], [text_chunk("Real answer")])
    session = make_session(client)
    events = list(session.ask("q"))
    assert events == [TextDelta("Real answer")]
    assert "tools" not in client.requests[1]
    assert client.requests[1]["messages"][-1]["content"] == agent._ANSWER_NOW
    assert session.messages[-1] == {"role": "assistant", "content": "Real answer"}


def test_still_empty_after_retry_shows_notice():
    events = list(make_session(FakeClient([], [])).ask("q"))
    assert events == [TextDelta(agent._EMPTY_ANSWER)]


def test_thinking_event_emitted_once_per_response():
    def reasoning_chunk(text):
        return NS(choices=[NS(delta=NS(content=None, tool_calls=None, reasoning_content=text))])

    client = FakeClient([reasoning_chunk("hmm"), reasoning_chunk("more"), text_chunk("A")])
    assert list(make_session(client).ask("q")) == [agent.Thinking(), TextDelta("A")]


def test_missing_ids_and_indexes_are_filled_in(monkeypatch):
    monkeypatch.setattr(agent, "run_tool", lambda *a: "[]")
    client = FakeClient(
        [tool_chunk(None, None, "web_search", json.dumps({"query": "a"}))],
        [text_chunk("ok")],
    )
    session = make_session(client)
    list(session.ask("q"))
    assistant = session.messages[2]
    tool_msg = session.messages[3]
    assert assistant["tool_calls"][0]["id"] == tool_msg["tool_call_id"] != ""


def test_set_web_updates_system_prompt():
    session = make_session(FakeClient())
    assert "web_search" in session.messages[0]["content"]
    session.set_web(False)
    assert "web_search" not in session.messages[0]["content"]
