from uuid import uuid4
from unittest.mock import Mock, patch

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

    document_type = "IDENTITY_PROFILE"
    original_filename = "synthetic_identity_profile.pdf"

    fake_db = Mock()
    fake_db.execute.return_value.all.return_value = [
        (fake_chunk, document_type, original_filename, 0.15)
    ]

    fake_embedding = [0.1] * 768

    with patch(
        "backend.app.modules.rag.retrieval.generate_query_embedding",
        return_value=fake_embedding,
    ):
        results = retrieve_relevant_chunks(
            db=fake_db,
            question="What is the applicant's date of birth?",
            document_id=document_id,
            top_k=5,
        )

    assert len(results) == 1
    assert results[0]["document_id"] == document_id
    assert results[0]["chunk_id"] == chunk_id
    assert results[0]["content"] == "Applicant date of birth is 14 August 1996."
    assert results[0]["document_type"] == document_type
    assert results[0]["original_filename"] == original_filename
    assert results[0]["page_number"] == 1
    assert results[0]["similarity_score"] == pytest.approx(0.85)


def test_empty_question_raises_error():
    with pytest.raises(ValueError, match="Question cannot be empty"):
        retrieve_relevant_chunks(
            db=Mock(),
            question=" ",
            document_id=uuid4(),
        )


def test_invalid_top_k_raises_error():
    with pytest.raises(ValueError, match="top_k"):
        retrieve_relevant_chunks(
            db=Mock(),
            question="Test question",
            document_id=uuid4(),
            top_k=0,
        )


def test_application_id_is_required():
    with pytest.raises(ValueError, match="required"):
        retrieve_relevant_chunks(
            db=Mock(),
            question="Test question",
        )


def test_document_and_application_id_cannot_both_be_provided():
    with pytest.raises(ValueError, match="either document_id or application_id"):
        retrieve_relevant_chunks(
            db=Mock(),
            question="Test question",
            document_id=uuid4(),
            application_id=uuid4(),
        )


def test_retrieval_applies_single_document_type_filter():
    fake_db = Mock()
    fake_db.execute.return_value.all.return_value = []

    with patch(
        "backend.app.modules.rag.retrieval.generate_query_embedding",
        return_value=[0.1] * 768,
    ):
        retrieve_relevant_chunks(
            db=fake_db,
            question="What is the monthly salary?",
            application_id=uuid4(),
            document_types=["payslip"],
        )

    statement = fake_db.execute.call_args.args[0]
    compiled = statement.compile()

    assert "document_type" in str(statement.whereclause)
    assert any(
        value == ["payslip"]
        for value in compiled.params.values()
    )


def test_retrieval_applies_multiple_document_type_filters():
    fake_db = Mock()
    fake_db.execute.return_value.all.return_value = []

    with patch(
        "backend.app.modules.rag.retrieval.generate_query_embedding",
        return_value=[0.1] * 768,
    ):
        retrieve_relevant_chunks(
            db=fake_db,
            question="Does salary match bank credits?",
            application_id=uuid4(),
            document_types=["payslip", "bank_statement"],
        )

    statement = fake_db.execute.call_args.args[0]
    compiled = statement.compile()

    assert "document_type" in str(statement.whereclause)

    filter_values = [
        value
        for value in compiled.params.values()
        if isinstance(value, list)
    ]

    assert any(
        set(value) == {"payslip", "bank_statement"}
        for value in filter_values
    )


def test_retrieval_without_document_type_filter_searches_all_types():
    fake_db = Mock()
    fake_db.execute.return_value.all.return_value = []

    with patch(
        "backend.app.modules.rag.retrieval.generate_query_embedding",
        return_value=[0.1] * 768,
    ):
        retrieve_relevant_chunks(
            db=fake_db,
            question="Summarize all available documents.",
            application_id=uuid4(),
        )

    statement = fake_db.execute.call_args.args[0]

    assert "document_type" not in str(statement.whereclause)

def test_reviewer_retrieval_filters_by_assigned_documents():
    reviewer_id = uuid4()

    fake_reviewer = Mock()
    fake_reviewer.id = reviewer_id
    fake_reviewer.role = "reviewer"

    fake_db = Mock()
    fake_db.execute.return_value.all.return_value = []

    with patch(
        "backend.app.modules.rag.retrieval.generate_query_embedding",
        return_value=[0.1] * 768,
    ):
        retrieve_relevant_chunks(
            db=fake_db,
            question="What is the applicant's salary?",
            application_id=uuid4(),
            current_user=fake_reviewer,
        )

    statement = fake_db.execute.call_args.args[0]
    compiled = statement.compile()

    sql = str(compiled).lower()

    assert "review_cases" in sql
    assert "verification_results" in sql
    assert "assigned_reviewer_id" in sql

    assert reviewer_id in compiled.params.values()