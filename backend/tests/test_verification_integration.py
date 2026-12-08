from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from backend.app.models import Applicant, Application, Document
from backend.app.models.review_case import ReviewCase
from backend.app.models.verification_result import VerificationResult
from backend.app.api.v1.routes import verification


def create_verification_setup(
    db_session,
    tmp_path,
    include_identity=False,
):
    applicant = Applicant(
        full_name="Verification Integration Applicant",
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

    def create_document(document_type, filename):
        file_path = tmp_path / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(b"%PDF-1.4 synthetic test document")

        document = Document(
            application_id=application.id,
            document_type=document_type,
            original_filename=filename,
            stored_filename=filename,
            storage_path=str(file_path),
            content_type="application/pdf",
            file_size_bytes=file_path.stat().st_size,
            sha256=uuid4().hex * 2,
            status="processed",
        )

        db_session.add(document)
        db_session.flush()

        return document

    payslip = create_document(
        "payslip",
        "verification_payslip.pdf",
    )

    bank_statement = create_document(
        "bank_statement",
        "verification_bank_statement.pdf",
    )

    identity = None

    if include_identity:
        identity = create_document(
            "pan",
            "verification_identity.pdf",
        )

    db_session.commit()

    return application, payslip, bank_statement, identity


def make_verification_result(overall_status="passed"):
    return {
        "overall_status": overall_status,
        "extracted_data": {
            "payslip": {
                "employee_name": "Aarav Mehta",
                "gross_salary": Decimal("70000.00"),
                "total_deductions": Decimal("11500.00"),
                "net_salary": Decimal("58500.00"),
            },
            "bank_statement": {
                "closing_balance": Decimal("138450.00"),
            },
        },
        "verification": {
            "salary_calculation": {
                "status": "passed",
            },
            "bank_salary_matching": {
                "status": overall_status,
            },
        },
        "bank_reconciliation_issues": [],
    }


def test_successful_verification_saves_result(
    client,
    db_session,
    tmp_path,
    monkeypatch,
    admin_headers,
):
    application, payslip, bank_statement, _ = (
        create_verification_setup(db_session, tmp_path)
    )

    expected_result = make_verification_result("passed")

    def fake_process_salary_verification(**kwargs):
        assert kwargs["payslip_path"] == payslip.storage_path
        assert kwargs["bank_statement_path"] == bank_statement.storage_path
        assert kwargs["identity_document_path"] is None

        return expected_result

    monkeypatch.setattr(
        verification,
        "process_salary_verification",
        fake_process_salary_verification,
    )

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
        },
    )

    assert response.status_code == 200

    response_data = response.json()

    assert response_data["overall_status"] == "passed"
    assert response_data["review_case"] is None
    assert response_data["verification_id"]

    assert response_data["application_id"] == str(application.id)

    assert response_data["document_ids"]["payslip_document_id"] == str(
        payslip.id
    )

    assert response_data["document_ids"]["bank_statement_document_id"] == str(
        bank_statement.id
    )

    saved_record = (
        db_session.query(VerificationResult)
        .filter(
            VerificationResult.application_id == application.id
        )
        .first()
    )

    assert saved_record is not None
    assert saved_record.overall_status == "passed"

    assert saved_record.result_data["extracted_data"]["payslip"][
        "gross_salary"
    ] == "70000.00"

    review_count = (
        db_session.query(ReviewCase)
        .filter(
            ReviewCase.verification_result_id == saved_record.id
        )
        .count()
    )

    assert review_count == 0


def test_review_required_verification_creates_review_case(
    client,
    db_session,
    tmp_path,
    monkeypatch,
    admin_headers,
):
    application, payslip, bank_statement, _ = (
        create_verification_setup(db_session, tmp_path)
    )

    monkeypatch.setattr(
        verification,
        "process_salary_verification",
        lambda **kwargs: make_verification_result("review_required"),
    )

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
        },
    )

    assert response.status_code == 200

    response_data = response.json()

    assert response_data["overall_status"] == "review_required"
    assert response_data["review_case"] is not None
    assert response_data["review_case"]["review_status"] == "pending"

    review_case = db_session.get(
        ReviewCase,
        response_data["review_case"]["review_case_id"],
    )

    assert review_case is not None
    assert review_case.review_status == "pending"
    assert str(review_case.verification_result_id) == (
        response_data["verification_id"]
    )
    assert review_case.document_id is None


def test_failed_verification_creates_review_case(
    client,
    db_session,
    tmp_path,
    monkeypatch,
    admin_headers,
):
    _, payslip, bank_statement, _ = (
        create_verification_setup(db_session, tmp_path)
    )

    monkeypatch.setattr(
        verification,
        "process_salary_verification",
        lambda **kwargs: make_verification_result("failed"),
    )

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
        },
    )

    assert response.status_code == 200
    assert response.json()["overall_status"] == "failed"
    assert response.json()["review_case"] is not None


def test_verification_with_identity_document(
    client,
    db_session,
    tmp_path,
    monkeypatch,
    admin_headers,
):
    _, payslip, bank_statement, identity = (
        create_verification_setup(
            db_session,
            tmp_path,
            include_identity=True,
        )
    )

    captured_arguments = {}

    def fake_process_salary_verification(**kwargs):
        captured_arguments.update(kwargs)
        return make_verification_result("passed")

    monkeypatch.setattr(
        verification,
        "process_salary_verification",
        fake_process_salary_verification,
    )

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
            "identity_document_id": str(identity.id),
        },
    )

    assert response.status_code == 200
    assert captured_arguments["identity_document_path"] == (
        identity.storage_path
    )


def test_missing_payslip_returns_404(client, admin_headers):
    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(uuid4()),
            "bank_statement_document_id": str(uuid4()),
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Payslip document not found."


def test_missing_bank_statement_returns_404(
    client,
    db_session,
    tmp_path,
    admin_headers,
):
    _, payslip, _, _ = create_verification_setup(
        db_session,
        tmp_path,
    )

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(uuid4()),
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Bank statement document not found."
    )


def test_wrong_payslip_document_type_returns_400(
    client,
    db_session,
    tmp_path,
    admin_headers,
):
    application, _, bank_statement, _ = (
        create_verification_setup(db_session, tmp_path)
    )

    wrong_document = Document(
        application_id=application.id,
        document_type="pan",
        original_filename="wrong_type.pdf",
        stored_filename="wrong_type.pdf",
        storage_path=str(tmp_path / "verification_payslip.pdf"),
        content_type="application/pdf",
        file_size_bytes=100,
        sha256=uuid4().hex * 2,
        status="processed",
    )

    db_session.add(wrong_document)
    db_session.commit()

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(wrong_document.id),
            "bank_statement_document_id": str(bank_statement.id),
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Selected document is not a payslip."
    )


def test_documents_from_different_applications_are_rejected(
    client,
    db_session,
    tmp_path,
    admin_headers,
):
    _, payslip, _, _ = create_verification_setup(
        db_session,
        tmp_path / "first",
    )

    second_applicant = Applicant(
        full_name="Second Verification Applicant",
        phone_number="8888888888",
    )
    db_session.add(second_applicant)
    db_session.flush()

    second_application = Application(
        applicant_id=second_applicant.id,
        loan_type="Personal Loan",
        requested_amount=Decimal("150000.00"),
    )
    db_session.add(second_application)
    db_session.flush()

    bank_file = tmp_path / "second" / "different_bank_statement.pdf"
    bank_file.parent.mkdir(parents=True, exist_ok=True)
    bank_file.write_bytes(b"%PDF-1.4 synthetic bank statement")

    bank_statement = Document(
        application_id=second_application.id,
        document_type="bank_statement",
        original_filename="different_bank_statement.pdf",
        stored_filename="different_bank_statement.pdf",
        storage_path=str(bank_file),
        content_type="application/pdf",
        file_size_bytes=bank_file.stat().st_size,
        sha256=uuid4().hex * 2,
        status="processed",
    )

    db_session.add(bank_statement)
    db_session.commit()

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "All documents must belong to the same application."
    )


def test_missing_stored_file_returns_404(
    client,
    db_session,
    tmp_path,
    admin_headers,
):
    _, payslip, bank_statement, _ = create_verification_setup(
        db_session,
        tmp_path,
    )

    Path(payslip.storage_path).unlink()

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        f"Stored file not found: {payslip.original_filename}"
    )


def test_non_pdf_content_type_is_rejected(
    client,
    db_session,
    tmp_path,
    admin_headers,
):
    _, payslip, bank_statement, _ = create_verification_setup(
        db_session,
        tmp_path,
    )

    payslip.content_type = "image/png"
    db_session.commit()

    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        f"{payslip.original_filename} is not a PDF."
    )


def test_invalid_verification_request_is_rejected(
    client,
    admin_headers,
):
    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(uuid4()),
        },
    )

    assert response.status_code == 422


def test_extra_request_fields_are_rejected(
    client,
    admin_headers,
):
    response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(uuid4()),
            "bank_statement_document_id": str(uuid4()),
            "unexpected_field": "not allowed",
        },
    )

    assert response.status_code == 422


def test_get_verification_by_id(
    client,
    db_session,
    tmp_path,
    monkeypatch,
    admin_headers,
):
    _, payslip, bank_statement, _ = create_verification_setup(
        db_session,
        tmp_path,
    )

    monkeypatch.setattr(
        verification,
        "process_salary_verification",
        lambda **kwargs: make_verification_result("passed"),
    )

    create_response = client.post(
        "/api/v1/verification/salary",
        headers=admin_headers,
        json={
            "payslip_document_id": str(payslip.id),
            "bank_statement_document_id": str(bank_statement.id),
        },
    )

    verification_id = create_response.json()["verification_id"]

    response = client.get(
        f"/api/v1/verification/{verification_id}",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["verification_id"] == verification_id
    assert response.json()["overall_status"] == "passed"


def test_get_missing_verification_returns_404(
    client,
    admin_headers,
):
    response = client.get(
        f"/api/v1/verification/{uuid4()}",
        headers=admin_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "Verification result not found."
    )


def test_get_application_verification_history(
    client,
    db_session,
    tmp_path,
    monkeypatch,
    admin_headers,
):
    application, payslip, bank_statement, _ = (
        create_verification_setup(db_session, tmp_path)
    )

    monkeypatch.setattr(
        verification,
        "process_salary_verification",
        lambda **kwargs: make_verification_result("passed"),
    )

    for _ in range(2):
        response = client.post(
            "/api/v1/verification/salary",
            headers=admin_headers,
            json={
                "payslip_document_id": str(payslip.id),
                "bank_statement_document_id": str(bank_statement.id),
            },
        )
        assert response.status_code == 200

    history_response = client.get(
        f"/api/v1/verification/applications/{application.id}",
        headers=admin_headers,
    )

    assert history_response.status_code == 200

    history = history_response.json()

    assert history["application_id"] == str(application.id)
    assert history["total_verifications"] == 2
    assert len(history["verification_history"]) == 2


def test_missing_application_history_returns_404(
    client,
    admin_headers,
):
    response = client.get(
        f"/api/v1/verification/applications/{uuid4()}",
        headers=admin_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Application not found."
