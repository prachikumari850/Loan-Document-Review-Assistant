from unittest.mock import patch

from backend.app.modules.verification.service import (
    process_salary_verification,
)

from datetime import date
from decimal import Decimal

from backend.app.schemas.extraction import PayslipExtraction
from backend.app.schemas.bank_statement import (
    BankStatementExtraction,
)

@patch(
    "backend.app.modules.verification.service.verify_bank_salary"
)
@patch(
    "backend.app.modules.verification.service.verify_salary"
)
@patch(
    "backend.app.modules.verification.service.parse_bank_statement"
)
@patch(
    "backend.app.modules.verification.service.extract_payslip_fields"
)
@patch(
    "backend.app.modules.verification.service.extract_document_text"
)
def test_reconciliation_issues_require_manual_review(
    mock_extract_document,
    mock_extract_payslip,
    mock_parse_bank,
    mock_verify_salary,
    mock_verify_bank_salary,
    tmp_path,
):
    payslip_file = tmp_path / "payslip.pdf"
    bank_file = tmp_path / "bank.pdf"

    payslip_file.write_bytes(b"test")
    bank_file.write_bytes(b"test")

    mock_extract_document.return_value = {
        "pages": [{"text": "Sample payslip"}]
    }

    mock_extract_payslip.return_value = PayslipExtraction(
        employee_name="Aarav Mehta",
        gross_salary=Decimal("70000.00"),
        total_deductions=Decimal("11500.00"),
        net_salary=Decimal("58500.00"),
    )

    mock_parse_bank.return_value = {
        "extraction": BankStatementExtraction(
            bank_name="SAMPLE NATIONAL BANK",
            account_last_four="4321",
            statement_start_date=date(2026, 1, 1),
            statement_end_date=date(2026, 3, 31),
            opening_balance=Decimal("15000.00"),
            transactions=[],
        ),
        "reconciliation_issues": [
            {
                "message": "Running balance does not reconcile."
            }
        ],
    }

    mock_verify_salary.return_value = {
        "status": "passed"
    }

    mock_verify_bank_salary.return_value = {
        "status": "passed"
    }

    result = process_salary_verification(
        payslip_path=str(payslip_file),
        bank_statement_path=str(bank_file),
    )

    assert result["overall_status"] == "review_required"
    assert len(result["bank_reconciliation_issues"]) == 1
