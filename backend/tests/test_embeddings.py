from unittest.mock import patch, Mock

import pytest

from backend.app.integrations.embeddings import (
    generate_embedding,
    generate_document_embedding,
    generate_query_embedding,
    EXPECTED_DIMENSIONS,
)


def create_fake_response():
    fake_vector = [0.1] * EXPECTED_DIMENSIONS

    fake_response = Mock()
    fake_response.json.return_value = {
        "embeddings": [fake_vector]
    }
    fake_response.raise_for_status.return_value = None

    return fake_response, fake_vector


def test_generate_embedding_returns_768_dimensions():
    fake_response, fake_vector = create_fake_response()

    with patch(
        "backend.app.integrations.embeddings.httpx.post",
        return_value=fake_response,
    ):
        result = generate_embedding("Loan applicant salary verification")

    assert len(result) == 768
    assert result == fake_vector


def test_document_embedding_uses_search_document_prefix():
    fake_response, fake_vector = create_fake_response()

    with patch(
        "backend.app.integrations.embeddings.httpx.post",
        return_value=fake_response,
    ) as mock_post:
        result = generate_document_embedding(
            "Employee salary is 70000"
        )

    request_payload = mock_post.call_args.kwargs["json"]

    assert request_payload["input"] == (
        "search_document: Employee salary is 70000"
    )
    assert result == fake_vector


def test_query_embedding_uses_search_query_prefix():
    fake_response, fake_vector = create_fake_response()

    with patch(
        "backend.app.integrations.embeddings.httpx.post",
        return_value=fake_response,
    ) as mock_post:
        result = generate_query_embedding(
            "What is the employee salary?"
        )

    request_payload = mock_post.call_args.kwargs["json"]

    assert request_payload["input"] == (
        "search_query: What is the employee salary?"
    )
    assert result == fake_vector


def test_empty_text_raises_error():
    with pytest.raises(ValueError):
        generate_embedding("   ")


def test_document_embedding_rejects_empty_text():
    with pytest.raises(ValueError):
        generate_document_embedding("   ")


def test_query_embedding_rejects_empty_text():
    with pytest.raises(ValueError):
        generate_query_embedding("   ")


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
