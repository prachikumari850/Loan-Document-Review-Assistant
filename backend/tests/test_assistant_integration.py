from decimal import Decimal
from uuid import uuid4

import pytest

from backend.app.models import Applicant, Application, Document
from backend.app.models.review_case import ReviewCase
from backend.app.models.user import User
from backend.app.api.v1.routes import assistant


def create_test_document(db_session):
    applicant = Applicant(
        full_name="Assistant Integration Applicant",
        phone_number="9999999999",
    )
    db_session.add(applicant)
    db_session.flush()

    application = Application(
        applicant_id=applicant.id,
        loan_type="Personal Loan",
        requested_amount=Decimal("250000.00"),
    )
    db_session.add(application)
    db_session.flush()

    document = Document(
        application_id=application.id,
        document_type="payslip",
        original_filename="assistant_test_payslip.pdf",
        stored_filename="assistant_test_payslip.pdf",
        storage_path="storage/uploads/assistant_test_payslip.pdf",
        content_type="application/pdf",
        file_size_bytes=100,
        sha256="c" * 64,
        status="processed",
    )
    db_session.add(document)
    db_session.commit()

    return document

def test_reviewer_cannot_access_unassigned_document(
    client,
    db_session,
    reviewer_headers,
):
    document = create_test_document(db_session)

    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
            "document_id": str(document.id),
        },
        headers=reviewer_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You do not have access to this document."
    )

def test_ask_question_with_document_scope(
    client,
    db_session,
    monkeypatch,
    admin_headers,
):
    document = create_test_document(db_session)

    expected_result = {
        "question": "What is the net salary?",
        "answer": "The net salary is INR 58,500.",
        "sources": [
            {
                "document_id": str(document.id),
                "document_type": "payslip",
                "file_name": "assistant_test_payslip.pdf",
            }
        ],
    }

    def fake_generate_rag_answer(**kwargs):
        assert kwargs["document_id"] == document.id
        assert kwargs["application_id"] is None
        assert kwargs["top_k"] == 5
        return expected_result

    monkeypatch.setattr(
        assistant,
        "generate_rag_answer",
        fake_generate_rag_answer,
    )

    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
            "document_id": str(document.id),
        },
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json() == expected_result


def test_ask_question_with_application_scope(
    client,
    db_session,
    monkeypatch,
    admin_headers,
):
    document = create_test_document(db_session)

    expected_result = {
        "question": "What is the applicant's salary?",
        "answer": "The applicant's salary information is available.",
        "sources": [],
    }

    def fake_generate_rag_answer(**kwargs):
        assert kwargs["document_id"] is None
        assert kwargs["application_id"] == document.application_id
        assert kwargs["top_k"] == 5
        return expected_result

    monkeypatch.setattr(
        assistant,
        "generate_rag_answer",
        fake_generate_rag_answer,
    )

    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the applicant's salary?",
            "application_id": str(document.application_id),
        },
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json() == expected_result


def test_ask_question_with_missing_document_returns_404(
    client,
    admin_headers,
):
    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
            "document_id": str(uuid4()),
        },
        headers=admin_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."


def test_ask_question_with_missing_application_returns_404(client, admin_headers):
    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the applicant's salary?",
            "application_id": str(uuid4()),
        },
        headers=admin_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Application not found."


def test_ask_question_rejects_empty_question(client, admin_headers):
    document_id = str(uuid4())

    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "",
            "document_id": document_id,
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_ask_question_rejects_whitespace_question(client, admin_headers):
    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "   ",
            "document_id": str(uuid4()),
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_ask_question_requires_search_scope(client, admin_headers):
    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_ask_question_rejects_both_search_scopes(client, admin_headers):
    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
            "document_id": str(uuid4()),
            "application_id": str(uuid4()),
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_ask_question_rejects_extra_fields(client, admin_headers):
    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
            "document_id": str(uuid4()),
            "unexpected_field": "not allowed",
        },
        headers=admin_headers,
    )

    assert response.status_code == 422


def test_ask_question_converts_value_error_to_400(
    client,
    db_session,
    monkeypatch,
    admin_headers
):
    document = create_test_document(db_session)

    def fake_generate_rag_answer(**kwargs):
        raise ValueError("No readable document chunks found.")

    monkeypatch.setattr(
        assistant,
        "generate_rag_answer",
        fake_generate_rag_answer,
    )

    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
            "document_id": str(document.id),
        },
        headers=admin_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "No readable document chunks found."
    )


def test_ask_question_converts_runtime_error_to_503(
    client,
    db_session,
    monkeypatch,
    admin_headers
):
    document = create_test_document(db_session)

    def fake_generate_rag_answer(**kwargs):
        raise RuntimeError(
            "Cannot connect to Ollama. Make sure Ollama is running."
        )

    monkeypatch.setattr(
        assistant,
        "generate_rag_answer",
        fake_generate_rag_answer,
    )

    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
            "document_id": str(document.id),
        },
        headers=admin_headers,
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Cannot connect to Ollama. Make sure Ollama is running."
    )

def test_reviewer_can_access_assigned_document(
    client,
    db_session,
    monkeypatch,
    reviewer_headers,
):
    document = create_test_document(db_session)

    reviewer = db_session.query(User).filter(
        User.email == "test_reviewer@example.com"
    ).first()

    review_case = ReviewCase(
        document_id=document.id,
        assigned_reviewer_id=reviewer.id,
        assigned_reviewer=reviewer.full_name,
        review_status="pending",
    )

    db_session.add(review_case)
    db_session.flush()

    expected_result = {
        "question": "What is the net salary?",
        "answer": "The net salary is INR 58,500.",
        "sources": [],
    }

    def fake_generate_rag_answer(**kwargs):
        assert kwargs["document_id"] == document.id
        assert kwargs["current_user"].id == reviewer.id
        assert kwargs["current_user"].role == "reviewer"
        return expected_result

    monkeypatch.setattr(
        assistant,
        "generate_rag_answer",
        fake_generate_rag_answer,
    )

    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the net salary?",
            "document_id": str(document.id),
        },
        headers=reviewer_headers,
    )

    assert response.status_code == 200
    assert response.json() == expected_result


def test_reviewer_cannot_access_unassigned_application(
    client,
    db_session,
    reviewer_headers,
):
    document = create_test_document(db_session)

    response = client.post(
        "/api/v1/assistant/ask",
        json={
            "question": "What is the applicant's salary?",
            "application_id": str(document.application_id),
        },
        headers=reviewer_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You do not have access to this application."
    )
