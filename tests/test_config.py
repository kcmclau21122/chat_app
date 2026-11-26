"""Tests for settings resolution."""

import pytest

from chat_app.config import resolve_settings


def test_default_model_follows_backend(monkeypatch):
    monkeypatch.delenv("CHAT_APP_MODEL", raising=False)
    monkeypatch.delenv("CHAT_APP_BASE_URL", raising=False)
    assert resolve_settings(backend="ollama").model == "inkling-2-mini"
    lms = resolve_settings(backend="lmstudio")
    assert lms.model == "thinkingmachines/inkling-2-mini"
    assert lms.base_url == "http://localhost:1234/v1"


def test_explicit_values_override_environment(monkeypatch):
    monkeypatch.setenv("CHAT_APP_MODEL", "env-model")
    assert resolve_settings(backend="ollama").model == "env-model"
    assert resolve_settings(backend="ollama", model="cli-model").model == "cli-model"


def test_unknown_backend_rejected():
    with pytest.raises(ValueError):
        resolve_settings(backend="nope")
