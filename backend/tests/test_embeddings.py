from unittest.mock import patch, Mock

import pytest

from backend.app.integrations.embeddings import (
    generate_embedding,
    EXPECTED_DIMENSIONS,
)


def test_generate_embedding_returns_768_dimensions():
    fake_vector = [0.1] * EXPECTED_DIMENSIONS

    fake_response = Mock()
    fake_response.json.return_value = {
        "embeddings": [fake_vector]
    }
    fake_response.raise_for_status.return_value = None

    with patch(
        "backend.app.integrations.embeddings.httpx.post",
        return_value=fake_response,
    ):
        result = generate_embedding("Loan applicant salary verification")

    assert len(result) == 768
    assert result == fake_vector


def test_empty_text_raises_error():
    with pytest.raises(ValueError):
        generate_embedding("   ")


def test_wrong_embedding_dimension_raises_error():
    fake_response = Mock()
    fake_response.json.return_value = {
        "embeddings": [[0.1] * 100]
    }
    fake_response.raise_for_status.return_value = None

    with patch(
        "backend.app.integrations.embeddings.httpx.post",
        return_value=fake_response,
    ):
        with pytest.raises(ValueError, match="Expected 768 dimensions"):
            generate_embedding("Sample text")


def test_ollama_connection_error():
    import httpx

    with patch(
        "backend.app.integrations.embeddings.httpx.post",
        side_effect=httpx.ConnectError("Connection failed"),
    ):
        with pytest.raises(RuntimeError, match="Cannot connect to Ollama"):
            generate_embedding("Sample text")
