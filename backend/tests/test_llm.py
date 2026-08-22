from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from fastapi.testclient import TestClient

from app.config import Settings
from app.llm import LLMError, complete, ping
from app.main import app


def _anthropic_settings(**overrides) -> Settings:
    payload = {
        "llm_provider": "anthropic",
        "anthropic_api_key": "sk-ant-api03-test-key-for-unit-tests",
        "anthropic_model": "claude-sonnet-4-6",
        "openai_api_key": "sk-proj-placeholder-openai-replace-me",
    }
    payload.update(overrides)
    return Settings(_env_file=None, **payload)


def test_placeholder_key_is_rejected():
    settings = _anthropic_settings(
        anthropic_api_key="sk-ant-api03-dummy-reroute-ai-replace-me",
    )
    assert settings.llm_configured is False
    with pytest.raises(LLMError, match="placeholder"):
        complete("hello", settings=settings)


def test_complete_uses_anthropic_client():
    fake_message = SimpleNamespace(
        content=[SimpleNamespace(text="OK")],
        model="claude-sonnet-4-6",
        usage=SimpleNamespace(input_tokens=12, output_tokens=1),
    )
    fake_client = MagicMock()
    fake_client.messages.create.return_value = fake_message

    with patch("anthropic.Anthropic", return_value=fake_client):
        result = complete("ping", settings=_anthropic_settings())

    assert result.text == "OK"
    assert result.provider == "anthropic"
    fake_client.messages.create.assert_called_once()
    kwargs = fake_client.messages.create.call_args.kwargs
    assert kwargs["model"] == "claude-sonnet-4-6"
    assert kwargs["messages"][0]["content"] == "ping"


def test_ping_returns_ok_payload():
    fake_message = SimpleNamespace(
        content=[SimpleNamespace(text="OK")],
        model="claude-sonnet-4-6",
        usage=None,
    )
    fake_client = MagicMock()
    fake_client.messages.create.return_value = fake_message

    with patch("anthropic.Anthropic", return_value=fake_client):
        payload = ping(_anthropic_settings())

    assert payload == {
        "ok": True,
        "provider": "anthropic",
        "model": "claude-sonnet-4-6",
        "reply": "OK",
    }


def test_health_and_status_do_not_expose_api_key():
    with TestClient(app) as client:
        health = client.get("/health").json()
        status = client.get("/api/llm/status").json()
    blob = f"{health}{status}"
    assert "sk-ant-" not in blob
    assert "sk-proj-" not in blob
    assert "api_key" not in blob.lower()
    assert health["llm_provider"]
    assert "llm_configured" in health
    assert status["configured"] is True or status["provider"] == "none"
