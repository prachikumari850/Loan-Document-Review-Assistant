from types import SimpleNamespace
from unittest.mock import Mock

from backend.app.modules.verification import service


def setup_verification_mocks(monkeypatch, tmp_path, identity_name="Aarav Mehta"):
    # Create temporary PDF files so the service's file checks pass.
    payslip_file = tmp_path / "payslip.pdf"
    bank_file = tmp_path / "bank_statement.pdf"
    identity_file = tmp_path / "identity.pdf"

    payslip_file.write_bytes(b"fake pdf")
    bank_file.write_bytes(b"fake pdf")
    identity_file.write_bytes(b"fake pdf")

    # Mock payslip extraction.
    payslip_extraction = Mock()
    payslip_extraction.employee_name = "Aarav Mehta"
    payslip_extraction.model_dump.return_value = {
        "employee_name": "Aarav Mehta"
    }

    monkeypatch.setattr(
        service,
        "extract_payslip_fields",
        lambda document_text: payslip_extraction,
    )

    # Mock PDF text extraction.
    def mock_extract_document_text(pdf_path):
        return {
            "pages": [
                {"text": f"Text extracted from {Path(pdf_path).name}"}
            ]
        }

    from pathlib import Path

    monkeypatch.setattr(
        service,
        "extract_document_text",
        mock_extract_document_text,
    )

    # Mock bank statement parsing.
    bank_extraction = Mock()
    bank_extraction.model_dump.return_value = {
        "bank_name": "Sample National Bank"
    }

    monkeypatch.setattr(
        service,
        "parse_bank_statement",
        lambda pdf_path: {
            "extraction": bank_extraction,
            "reconciliation_issues": [],
        },
    )

    # Mock salary and bank verification.
    monkeypatch.setattr(
        service,
        "verify_salary",
        lambda extraction: {"status": "passed"},
    )

    monkeypatch.setattr(
        service,
        "verify_bank_salary",
        lambda payslip, bank_statement: {"status": "passed"},
    )

    # Mock identity extraction.
    identity_extraction = SimpleNamespace(
        full_name=identity_name,
        model_dump=lambda mode: {
            "full_name": identity_name
        },
    )

    monkeypatch.setattr(
        service,
        "extract_identity_fields",
        lambda document_text: identity_extraction,
    )

    return payslip_file, bank_file, identity_file


def test_three_document_verification_passes(
    monkeypatch,
    tmp_path,
):
    payslip_file, bank_file, identity_file = (
        setup_verification_mocks(monkeypatch, tmp_path)
    )

    result = service.process_salary_verification(
        payslip_path=str(payslip_file),
        bank_statement_path=str(bank_file),
        identity_document_path=str(identity_file),
    )

    assert result["overall_status"] == "passed"

    assert (
        result["verification"]["identity_name_matching"]["status"]
        == "passed"
    )

    assert (
        result["extracted_data"]["identity_document"]["full_name"]
        == "Aarav Mehta"
    )

    assert result["identity_document_file"] == "identity.pdf"


def test_identity_name_mismatch_requires_review(
    monkeypatch,
    tmp_path,
):
    payslip_file, bank_file, identity_file = (
        setup_verification_mocks(
            monkeypatch,
            tmp_path,
            identity_name="Rahul Sharma",
        )
    )

    result = service.process_salary_verification(
        payslip_path=str(payslip_file),
        bank_statement_path=str(bank_file),
        identity_document_path=str(identity_file),
    )

    assert result["overall_status"] == "review_required"

    assert (
        result["verification"]["identity_name_matching"]["status"]
        == "review_required"
    )


def test_two_document_workflow_still_works(
    monkeypatch,
    tmp_path,
):
    payslip_file, bank_file, _ = (
        setup_verification_mocks(monkeypatch, tmp_path)
    )

    result = service.process_salary_verification(
        payslip_path=str(payslip_file),
        bank_statement_path=str(bank_file),
    )

    assert result["overall_status"] == "passed"

    assert "identity_document" not in result["extracted_data"]

    assert "identity_name_matching" not in result["verification"]

    assert "identity_document_file" not in result
