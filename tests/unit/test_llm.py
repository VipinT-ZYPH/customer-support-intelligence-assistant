"""Unit tests for LLMProvider / OllamaProvider behavior and error handling."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.core.exceptions import LLMServiceError
from app.services.llm import OllamaProvider, create_llm_provider


def test_ollama_provider_detects_local_urls_for_proxy_bypass():
    local = OllamaProvider(base_url="http://localhost:11434")
    loopback = OllamaProvider(base_url="http://127.0.0.1:11434")
    remote = OllamaProvider(base_url="https://ollama.example.com")

    assert local._is_local_url() is True
    assert loopback._is_local_url() is True
    assert remote._is_local_url() is False


def test_ollama_provider_raises_timeout_error_as_504():
    provider = OllamaProvider(timeout_seconds=1.0)
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.side_effect = httpx.TimeoutException("timed out")

    with patch("app.services.llm.httpx.Client", return_value=mock_client):
        with pytest.raises(LLMServiceError) as exc_info:
            provider.generate("test query", "test context")
    assert exc_info.value.status_code == 504


def test_ollama_provider_raises_on_empty_response():
    provider = OllamaProvider()
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"response": "   "}

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.return_value = mock_resp

    with patch("app.services.llm.httpx.Client", return_value=mock_client):
        with pytest.raises(LLMServiceError) as exc_info:
            provider.generate("test query", "test context")
    assert exc_info.value.status_code == 502


def test_ollama_is_available_handles_missing_model():
    provider = OllamaProvider(model="mistral:latest")
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"models": [{"name": "llama3:8b"}]}

    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.get.return_value = mock_resp

    with patch("app.services.llm.httpx.Client", return_value=mock_client):
        ok, detail = provider.is_available()
    assert ok is False
    assert "not found" in detail


def test_create_llm_provider_rejects_unknown_provider():
    with pytest.raises(ValueError):
        create_llm_provider(
            provider_name="unsupported",
            base_url="http://localhost:11434",
            model="m",
            timeout_seconds=10,
            temperature=0.1,
            max_tokens=100,
            num_ctx=1024,
        )
