from pathlib import Path

import pytest

from backend.app.modules.documents.text_extractor import (
    extract_document_text,
)


# Project root / test_data
PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEST_DATA_DIR = PROJECT_ROOT / "test_data"


PAYSLIP = TEST_DATA_DIR / "synthetic_payslip_aarav_mehta_mar_2026.pdf"
BANK_STATEMENT = TEST_DATA_DIR / "synthetic_bank_statement_aarav_mehta_jan_mar_2026.pdf"
IDENTITY_PROFILE = TEST_DATA_DIR / "synthetic_identity_profile_aarav_mehta.pdf"


def extract_text(file_path: Path) -> str:
    """Extract text from a test PDF and combine all pages."""
    result = extract_document_text(str(file_path))

    return "\n".join(
        page["text"] for page in result["pages"]
    )


def test_payslip_extraction():
    assert PAYSLIP.exists(), f"Missing test file: {PAYSLIP}"

    result = extract_document_text(str(PAYSLIP))

    text = "\n".join(page["text"] for page in result["pages"])

    assert result["total_pages"] >= 1
    assert result["pages_with_text"] == result["total_pages"]

    assert "Aarav Mehta" in text
    assert "Northstar Analytics Private Limited" in text
    assert "70,000.00" in text
    assert "11,500.00" in text
    assert "58,500.00" in text

    assert all(
        page["extraction_method"] == "native"
        for page in result["pages"]
    )


def test_bank_statement_extraction():
    assert BANK_STATEMENT.exists(), f"Missing test file: {BANK_STATEMENT}"

    result = extract_document_text(str(BANK_STATEMENT))

    text = "\n".join(page["text"] for page in result["pages"])

    assert result["pages_with_text"] == result["total_pages"]

    assert "Aarav Mehta" in text
    assert "XXXXXX4321" in text
    assert "NORTHSTAR ANALYTICS" in text
    assert "58,500.00" in text
    assert "138,450.00" in text

    assert all(
        page["extraction_method"] == "native"
        for page in result["pages"]
    )


def test_identity_profile_extraction():
    assert IDENTITY_PROFILE.exists(), f"Missing test file: {IDENTITY_PROFILE}"

    result = extract_document_text(str(IDENTITY_PROFILE))

    text = "\n".join(page["text"] for page in result["pages"])

    assert result["pages_with_text"] == result["total_pages"]

    assert "Aarav Mehta" in text
    assert "14 August 1996" in text
    assert "Noida" in text
    assert "TEST-PAN-0001" in text
    assert "XXXX-XXXX-TEST" in text

    assert all(
        page["extraction_method"] == "native"
        for page in result["pages"]
    )


def test_missing_pdf_file():
    with pytest.raises(FileNotFoundError):
        extract_document_text(
            str(TEST_DATA_DIR / "does_not_exist.pdf")
        )


def test_invalid_file_extension():
    with pytest.raises(
        ValueError,
        match="Only PDF, JPG, JPEG and PNG files",
    ):
        extract_document_text(
            str(TEST_DATA_DIR / "synthetic_loan_test_expected_values.txt")
        )
