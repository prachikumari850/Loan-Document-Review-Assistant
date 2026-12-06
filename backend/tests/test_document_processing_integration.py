import json
from decimal import Decimal

from backend.app.models import (
    Applicant,
    Application,
    Document,
    DocumentExtraction,
    DocumentStructuredExtraction,
    ReviewCase,
)
from backend.app.schemas.extraction import PayslipExtraction
from backend.app.modules.documents import processing_service


def create_payslip_document(db_session, tmp_path):
    applicant = Applicant(
        full_name="Processing Test Applicant",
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

    file_path = tmp_path / "test_payslip.pdf"
    file_path.write_bytes(b"Test PDF placeholder")

    document = Document(
        application_id=application.id,
        document_type="payslip",
        original_filename="test_payslip.pdf",
        stored_filename="test_payslip.pdf",
        storage_path=str(file_path),
        content_type="application/pdf",
        file_size_bytes=file_path.stat().st_size,
        sha256="a" * 64,
        status="uploaded",
    )

    db_session.add(document)
    db_session.commit()

    return document


def mock_document_text(monkeypatch, text):
    def fake_extract_document_text(pdf_path):
        return {
            "file_name": "test_payslip.pdf",
            "total_pages": 1,
            "pages_with_text": 1 if text else 0,
            "pages": [
                {
                    "page_number": 1,
                    "text": text,
                    "extraction_method": "native",
                    "has_text": bool(text),
                }
            ],
        }

    monkeypatch.setattr(
        processing_service,
        "extract_document_text",
        fake_extract_document_text,
    )


def mock_payslip_extraction(
    monkeypatch,
    gross_salary,
    total_deductions,
    net_salary,
):
    extraction = PayslipExtraction(
        employee_name="Test Employee",
        gross_salary=Decimal(gross_salary),
        total_deductions=Decimal(total_deductions),
        net_salary=Decimal(net_salary),
        employee_name_evidence="Employee Name: Test Employee",
        gross_salary_evidence=f"Gross Earnings: {gross_salary}",
        total_deductions_evidence=f"Total Deductions: {total_deductions}",
        net_salary_evidence=f"Net Salary: {net_salary}",
    )

    monkeypatch.setattr(
        processing_service,
        "extract_payslip_fields",
        lambda document_text: extraction,
    )


def test_process_payslip_successfully(
    db_session,
    tmp_path,
    monkeypatch,
):
    document = create_payslip_document(
        db_session,
        tmp_path,
    )

    mock_document_text(
        monkeypatch,
        "Employee Name: Test Employee\nGross Earnings: 70000\n"
        "Total Deductions: 11500\nNet Salary: 58500",
    )

    mock_payslip_extraction(
        monkeypatch,
        "70000",
        "11500",
        "58500",
    )

    result = processing_service.process_document(
        db=db_session,
        document_id=document.id,
    )

    assert result["status"] == "processed"
    assert result["structured_extraction_status"] == "completed"
    assert result["total_pages"] == 1
    assert result["saved_pages"] == 1

    updated_document = db_session.get(
        Document,
        document.id,
    )

    assert updated_document.status == "processed"

    page_extractions = (
        db_session.query(DocumentExtraction)
        .filter(
            DocumentExtraction.document_id == document.id
        )
        .all()
    )

    assert len(page_extractions) == 1
    assert page_extractions[0].extraction_method == "native"

    structured_extraction = (
        db_session.query(DocumentStructuredExtraction)
        .filter(
            DocumentStructuredExtraction.document_id == document.id
        )
        .first()
    )

    assert structured_extraction is not None
    assert structured_extraction.extraction_status == "completed"

    extracted_data = json.loads(
        structured_extraction.extracted_data
    )

    assert extracted_data["employee_name"] == "Test Employee"
    assert extracted_data["salary_reconciliation"]["status"] == "passed"
    assert extracted_data["salary_reconciliation"]["expected_net_salary"] == "58500"

    review_case = (
        db_session.query(ReviewCase)
        .filter(ReviewCase.document_id == document.id)
        .first()
    )

    assert review_case is None


def test_incorrect_salary_reconciliation_creates_review_case(
    db_session,
    tmp_path,
    monkeypatch,
):
    document = create_payslip_document(
        db_session,
        tmp_path,
    )

    mock_document_text(
        monkeypatch,
        "Employee Name: Test Employee\nGross Earnings: 70000\n"
        "Total Deductions: 11500\nNet Salary: 60000",
    )

    mock_payslip_extraction(
        monkeypatch,
        "70000",
        "11500",
        "60000",
    )

    result = processing_service.process_document(
        db=db_session,
        document_id=document.id,
    )

    assert result["status"] == "review_required"
    assert result["structured_extraction_status"] == "review_required"

    updated_document = db_session.get(
        Document,
        document.id,
    )

    assert updated_document.status == "review_required"

    structured_extraction = (
        db_session.query(DocumentStructuredExtraction)
        .filter(
            DocumentStructuredExtraction.document_id == document.id
        )
        .first()
    )

    extracted_data = json.loads(
        structured_extraction.extracted_data
    )

    assert extracted_data["salary_reconciliation"]["status"] == "failed"
    assert extracted_data["salary_reconciliation"]["expected_net_salary"] == "58500"
    assert extracted_data["salary_reconciliation"]["extracted_net_salary"] == "60000"

    review_case = (
        db_session.query(ReviewCase)
        .filter(ReviewCase.document_id == document.id)
        .first()
    )

    assert review_case is not None
    assert review_case.review_status == "pending"
    assert review_case.verification_result_id is None


def test_empty_document_text_requires_manual_review(
    db_session,
    tmp_path,
    monkeypatch,
):
    document = create_payslip_document(
        db_session,
        tmp_path,
    )

    mock_document_text(
        monkeypatch,
        "",
    )

    result = processing_service.process_document(
        db=db_session,
        document_id=document.id,
    )

    assert result["status"] == "review_required"
    assert result["structured_extraction_status"] == "review_required"

    structured_extraction = (
        db_session.query(DocumentStructuredExtraction)
        .filter(
            DocumentStructuredExtraction.document_id == document.id
        )
        .first()
    )

    assert structured_extraction is not None

    extracted_data = json.loads(
        structured_extraction.extracted_data
    )

    assert "Manual review is required" in extracted_data["message"]

    review_case = (
        db_session.query(ReviewCase)
        .filter(ReviewCase.document_id == document.id)
        .first()
    )

    assert review_case is not None
    assert review_case.review_status == "pending"
