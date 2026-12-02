from unittest.mock import patch, Mock
from uuid import uuid4

import pytest

from backend.app.modules.rag.retrieval import retrieve_relevant_chunks


def test_retrieval_returns_matching_chunks():
    document_id = uuid4()
    chunk_id = uuid4()

    fake_chunk = Mock()
    fake_chunk.id = chunk_id
    fake_chunk.document_id = document_id
    fake_chunk.chunk_index = 0
    fake_chunk.content = "Applicant date of birth is 14 August 1996."
    fake_chunk.page_number = 1

    fake_db = Mock()
    fake_db.execute.return_value.all.return_value = [
        (fake_chunk, 0.15)
    ]

    fake_embedding = [0.1] * 768

    with patch(
        "backend.app.modules.rag.retrieval.generate_embedding",
        return_value=fake_embedding,
    ):
        results = retrieve_relevant_chunks(
            db=fake_db,
            question="What is the applicant's date of birth?",
            document_id=document_id,
            top_k=5,
        )

    assert len(results) == 1
    assert results[0]["chunk_id"] == chunk_id
    assert results[0]["page_number"] == 1
    assert results[0]["similarity_score"] == pytest.approx(0.85)


def test_empty_question_raises_error():
    with pytest.raises(ValueError, match="Question cannot be empty"):
        retrieve_relevant_chunks(
            db=Mock(),
            question="   ",
        )


def test_invalid_top_k_raises_error():
    with pytest.raises(ValueError, match="top_k must be greater than zero"):
        retrieve_relevant_chunks(
            db=Mock(),
            question="What is the applicant's name?",
            top_k=0,
        )


def test_application_id_is_required():
    with pytest.raises(ValueError, match="A document_id or application_id is required"):
        retrieve_relevant_chunks(
            db=Mock(),
            question="What is the applicant's salary?",
        )


def test_document_and_application_id_cannot_both_be_provided():
    with pytest.raises(ValueError, match="not both"):
        retrieve_relevant_chunks(
            db=Mock(),
            question="What is the applicant's salary?",
            document_id=uuid4(),
            application_id=uuid4(),
        )
