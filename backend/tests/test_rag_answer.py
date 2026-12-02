from uuid import uuid4
from unittest.mock import Mock, patch

import pytest

from backend.app.modules.rag.answer import generate_rag_answer


def test_generate_rag_answer_returns_answer_and_sources():
    document_id = uuid4()
    chunk_id = uuid4()

    fake_chunk = {
        "document_id": document_id,
        "document_type": "IDENTITY_PROFILE",
        "original_filename": "synthetic_identity_profile.pdf",
        "chunk_id": chunk_id,
        "chunk_index": 0,
        "page_number": 1,
        "content": "Applicant date of birth is 14 August 1996.",
        "similarity_score": 0.85,
    }

    fake_response = Mock()
    fake_response.json.return_value = {
        "response": "The applicant's date of birth is 14 August 1996."
    }
    fake_response.raise_for_status.return_value = None

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.httpx.post",
            return_value=fake_response,
        ),
    ):
        result = generate_rag_answer(
            db=Mock(),
            question="What is the applicant's date of birth?",
            document_id=document_id,
        )

    assert result["answer"] == (
        "The applicant's date of birth is 14 August 1996."
    )

    assert len(result["sources"]) == 1

    source = result["sources"][0]

    assert source["document_id"] == str(document_id)
    assert source["document_type"] == "IDENTITY_PROFILE"
    assert source["file_name"] == "synthetic_identity_profile.pdf"
    assert source["chunk_id"] == str(chunk_id)
    assert source["chunk_index"] == 0
    assert source["page_number"] == 1
    assert source["evidence_text"] == (
        "Applicant date of birth is 14 August 1996."
    )
    assert source["similarity_score"] == 0.85


def test_no_relevant_chunks_returns_no_information():
    with patch(
        "backend.app.modules.rag.answer.retrieve_relevant_chunks",
        return_value=[],
    ):
        result = generate_rag_answer(
            db=Mock(),
            question="What is the applicant's date of birth?",
            document_id=uuid4(),
        )

    assert result["answer"] == (
        "I could not find relevant information in the available documents."
    )
    assert result["sources"] == []


def test_empty_question_raises_error():
    with pytest.raises(ValueError, match="Question cannot be empty"):
        generate_rag_answer(
            db=Mock(),
            question=" ",
            document_id=uuid4(),
        )
