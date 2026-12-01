from decimal import Decimal

from backend.app.schemas.extraction import PayslipExtraction
from backend.app.modules.verification.salary_rules import verify_salary


def test_salary_calculation_passes():
    extraction = PayslipExtraction(
        employee_name="Aarav Mehta",
        gross_salary=Decimal("70000"),
        total_deductions=Decimal("11500"),
        net_salary=Decimal("58500"),
    )

    result = verify_salary(extraction)

    assert result["status"] == "passed"
    assert result["difference"] == Decimal("0")


def test_salary_calculation_fails():
    extraction = PayslipExtraction(
        employee_name="Aarav Mehta",
        gross_salary=Decimal("70000"),
        total_deductions=Decimal("11500"),
        net_salary=Decimal("60000"),
    )

    result = verify_salary(extraction)

    assert result["status"] == "failed"
    assert result["difference"] == Decimal("1500")


def test_missing_salary_value_requires_review():
    extraction = PayslipExtraction(
        employee_name="Aarav Mehta",
        gross_salary=Decimal("70000"),
        total_deductions=None,
        net_salary=Decimal("58500"),
    )

    result = verify_salary(extraction)

    assert result["status"] == "review_required"
    assert "total_deductions" in result["missing_fields"]


def test_negative_salary_value_fails():
    extraction = PayslipExtraction(
        employee_name="Aarav Mehta",
        gross_salary=Decimal("-70000"),
        total_deductions=Decimal("11500"),
        net_salary=Decimal("58500"),
    )

    result = verify_salary(extraction)

    assert result["status"] == "failed"


def test_deductions_exceeding_gross_salary_fails():
    extraction = PayslipExtraction(
        employee_name="Aarav Mehta",
        gross_salary=Decimal("50000"),
        total_deductions=Decimal("60000"),
        net_salary=Decimal("10000"),
    )

    result = verify_salary(extraction)

    assert result["status"] == "failed"
    assert result["message"] == (
        "Total deductions cannot exceed gross salary."
    )
