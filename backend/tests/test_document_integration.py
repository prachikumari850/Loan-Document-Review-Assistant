import json
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest

from backend.app.models import (
    Applicant,
    Application,
    Document,
    DocumentExtraction,
    DocumentStructuredExtraction,
)


VALID_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj\n"
    b"<< /Type /Catalog >>\n"
    b"endobj\n"
    b"%%EOF"
)


@pytest.fixture
def application(client, db_session):
    applicant = Applicant(
        full_name="Document Integration Applicant",
        phone_number="9999999999",
    )

    db_session.add(applicant)
    db_session.commit()

    application = Application(
        applicant_id=applicant.id,
        loan_type="Personal Loan",
        requested_amount=Decimal("250000.00"),
    )

    db_session.add(application)
    db_session.commit()

    return application


@pytest.fixture
def temporary_upload_directory(monkeypatch, tmp_path):
    from backend.app.modules.documents import storage

    upload_directory = tmp_path / "uploads"
    monkeypatch.setattr(storage, "UPLOAD_DIR", upload_directory)

    return upload_directory


def upload_test_pdf(
    client,
    application_id,
    admin_headers,
    filename="test.pdf",
):
    return client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={
            "application_id": str(application_id),
            "document_type": "payslip",
        },
        files={
            "file": (
                filename,
                VALID_PDF,
                "application/pdf",
            )
        },
    )


def test_upload_document_successfully(
    client,
    application,
    db_session,
    temporary_upload_directory,
    admin_headers,
):
    response = upload_test_pdf(client, application.id, admin_headers)

    assert response.status_code == 201

    data = response.json()

    assert data["application_id"] == str(application.id)
    assert data["document_type"] == "payslip"
    assert data["original_filename"] == "test.pdf"
    assert data["content_type"] == "application/pdf"
    assert data["status"] == "uploaded"

    document = db_session.get(Document, data["id"])

    assert document is not None
    assert document.sha256
    assert Path(document.storage_path).exists()


def test_upload_rejects_invalid_extension(
    client,
    application,
    temporary_upload_directory,
    admin_headers,
):
    response = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={
            "application_id": str(application.id),
            "document_type": "payslip",
        },
        files={
            "file": (
                "test.txt",
                b"Some text",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400
    assert "Only PDF" in response.json()["detail"]


def test_upload_rejects_invalid_pdf_signature(
    client,
    application,
    temporary_upload_directory,
    admin_headers,
):
    response = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={
            "application_id": str(application.id),
            "document_type": "payslip",
        },
        files={
            "file": (
                "invalid.pdf",
                b"This is not a PDF file",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert "content is invalid" in response.json()["detail"]


def test_upload_rejects_duplicate_document(
    client,
    application,
    temporary_upload_directory,
    admin_headers,
):
    first_response = upload_test_pdf(
        client, application.id, admin_headers
    )

    assert first_response.status_code == 201

    second_response = upload_test_pdf(
        client, application.id, admin_headers
    )

    assert second_response.status_code == 409
    assert "already been uploaded" in second_response.json()["detail"]


def test_upload_returns_404_for_missing_application(
    client,
    temporary_upload_directory,
    admin_headers,
):
    response = upload_test_pdf(client, uuid4(), admin_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Application not found."


def test_upload_rejects_invalid_document_type(
    client,
    application,
    temporary_upload_directory,
    admin_headers,
):
    response = client.post(
        "/api/v1/documents/upload",
        headers=admin_headers,
        data={
            "application_id": str(application.id),
            "document_type": "unknown_type",
        },
        files={
            "file": (
                "test.pdf",
                VALID_PDF,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid document type."


def test_get_uploaded_document(
    client,
    application,
    temporary_upload_directory,
    admin_headers,
):
    created = upload_test_pdf(client, application.id, admin_headers)

    document_id = created.json()["id"]

    response = client.get(
        f"/api/v1/documents/{document_id}",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == document_id
    assert response.json()["document_type"] == "payslip"


def test_get_document_returns_404_for_missing_id(client, admin_headers):
    response = client.get(
        f"/api/v1/documents/{uuid4()}",
        headers=admin_headers,
    )

    assert response.status_code == 404


def test_get_application_documents(
    client,
    application,
    temporary_upload_directory,
    admin_headers,
):
    created = upload_test_pdf(client, application.id, admin_headers)

    response = client.get(
        f"/api/v1/documents/applications/{application.id}/documents",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == created.json()["id"]


def test_get_document_extractions(
    client,
    application,
    db_session,
    temporary_upload_directory,
    admin_headers,
):
    created = upload_test_pdf(client, application.id, admin_headers)
    document_id = created.json()["id"]

    extraction = DocumentExtraction(
        document_id=document_id,
        page_number=1,
        extracted_text="Employee Name: Test Employee",
        extraction_method="native",
    )

    db_session.add(extraction)
    db_session.commit()

    response = client.get(
        f"/api/v1/documents/{document_id}/extractions",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["page_number"] == 1
    assert response.json()[0]["extracted_text"] == "Employee Name: Test Employee"


def test_get_structured_document_extraction(
    client,
    application,
    db_session,
    temporary_upload_directory,
    admin_headers,
):
    created = upload_test_pdf(client, application.id, admin_headers)
    document_id = created.json()["id"]

    structured_data = {
        "employee_name": "Test Employee",
        "gross_salary": "70000",
        "total_deductions": "11500",
        "net_salary": "58500",
    }

    extraction = DocumentStructuredExtraction(
        document_id=document_id,
        extraction_status="completed",
        extracted_data=json.dumps(structured_data),
        extraction_method="ollama",
    )

    db_session.add(extraction)
    db_session.commit()

    response = client.get(
        f"/api/v1/documents/{document_id}/structured-extraction",
        headers=admin_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["extraction_status"] == "completed"
    assert json.loads(data["extracted_data"]) == structured_data


def test_process_document_calls_processing_service(
    client,
    application,
    monkeypatch,
    temporary_upload_directory,
    admin_headers,
):
    from backend.app.api.v1.routes import documents

    created = upload_test_pdf(client, application.id, admin_headers)
    document_id = created.json()["id"]

    expected_result = {
        "document_id": document_id,
        "status": "processed",
        "total_pages": 1,
    }

    def fake_process_document(db, document_id):
        return expected_result

    monkeypatch.setattr(
        documents,
        "process_document",
        fake_process_document,
    )

    response = client.post(
        f"/api/v1/documents/{document_id}/process",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json() == expected_result


def test_process_document_returns_404_for_missing_document(
    client,
    admin_headers,
):
    response = client.post(
        f"/api/v1/documents/{uuid4()}/process",
        headers=admin_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."
