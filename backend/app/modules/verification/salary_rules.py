from decimal import Decimal

from backend.app.schemas.extraction import PayslipExtraction


def verify_salary(extraction: PayslipExtraction) -> dict:
    """
    Verify salary calculations using deterministic rules.

    Gross salary - Total deductions = Net salary
    """

    gross_salary = extraction.gross_salary
    total_deductions = extraction.total_deductions
    net_salary = extraction.net_salary

    # Rule 1: Check required values.
    missing_fields = []

    if gross_salary is None:
        missing_fields.append("gross_salary")

    if total_deductions is None:
        missing_fields.append("total_deductions")

    if net_salary is None:
        missing_fields.append("net_salary")

    if missing_fields:
        return {
            "status": "review_required",
            "rule": "salary_calculation",
            "message": "Some salary values are missing.",
            "missing_fields": missing_fields,
            "expected_net_salary": None,
            "actual_net_salary": net_salary,
            "difference": None,
        }

    # Rule 2: Salary values cannot be negative.
    if (
        gross_salary < Decimal("0")
        or total_deductions < Decimal("0")
        or net_salary < Decimal("0")
    ):
        return {
            "status": "failed",
            "rule": "salary_calculation",
            "message": "Salary values cannot be negative.",
            "missing_fields": [],
            "expected_net_salary": None,
            "actual_net_salary": net_salary,
            "difference": None,
        }

    # Rule 3: Deductions cannot exceed gross salary.
    if total_deductions > gross_salary:
        return {
            "status": "failed",
            "rule": "salary_calculation",
            "message": "Total deductions cannot exceed gross salary.",
            "missing_fields": [],
            "expected_net_salary": None,
            "actual_net_salary": net_salary,
            "difference": None,
        }

    # Rule 4: Calculate expected net salary.
    expected_net_salary = gross_salary - total_deductions

    # Rule 5: Compare calculated and extracted net salary.
    difference = net_salary - expected_net_salary

    if difference == Decimal("0"):
        return {
            "status": "passed",
            "rule": "salary_calculation",
            "message": "Gross salary minus deductions equals net salary.",
            "missing_fields": [],
            "expected_net_salary": expected_net_salary,
            "actual_net_salary": net_salary,
            "difference": difference,
        }

    return {
        "status": "failed",
        "rule": "salary_calculation",
        "message": "Net salary does not match the calculated amount.",
        "missing_fields": [],
        "expected_net_salary": expected_net_salary,
        "actual_net_salary": net_salary,
        "difference": difference,
    }
