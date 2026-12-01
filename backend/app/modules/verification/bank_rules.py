from calendar import monthrange
from decimal import Decimal

from backend.app.schemas.extraction import PayslipExtraction
from backend.app.schemas.bank_statement import BankStatementExtraction


def get_fully_covered_months(
    start_date,
    end_date,
) -> list[tuple[int, int]]:
    """
    Return calendar months completely covered by the statement.

    Partial first or last months are excluded because the
    statement may not contain a complete month's transactions.
    """
    if start_date is None or end_date is None:
        return []

    months = []
    year = start_date.year
    month = start_date.month

    while (year, month) <= (end_date.year, end_date.month):
        last_day = monthrange(year, month)[1]

        month_start = start_date.replace(
            day=1,
            year=year,
            month=month,
        )
        month_end = start_date.replace(
            day=last_day,
            year=year,
            month=month,
        )

        if month_start >= start_date and month_end <= end_date:
            months.append((year, month))

        month += 1
        if month > 12:
            month = 1
            year += 1

    return months


def verify_bank_salary(
    payslip: PayslipExtraction,
    bank_statement: BankStatementExtraction,
) -> dict:
    """
    Compare payslip net salary with monthly salary credits
    in the bank statement.

    This checks consistency between documents. It does not
    establish document authenticity or loan eligibility.
    """

    if payslip.net_salary is None:
        return {
            "status": "review_required",
            "rule": "bank_salary_matching",
            "message": "Payslip net salary is missing.",
            "expected_salary": None,
            "matched_transactions": [],
            "missing_months": [],
            "mismatched_transactions": [],
        }

    if payslip.net_salary <= Decimal("0"):
        return {
            "status": "failed",
            "rule": "bank_salary_matching",
            "message": "Payslip net salary must be greater than zero.",
            "expected_salary": str(payslip.net_salary),
            "matched_transactions": [],
            "missing_months": [],
            "mismatched_transactions": [],
        }

    covered_months = get_fully_covered_months(
        bank_statement.statement_start_date,
        bank_statement.statement_end_date,
    )

    if not covered_months:
        return {
            "status": "review_required",
            "rule": "bank_salary_matching",
            "message": "Statement does not provide a complete calendar month for verification.",
            "expected_salary": str(payslip.net_salary),
            "matched_transactions": [],
            "missing_months": [],
            "mismatched_transactions": [],
        }

    salary_transactions = [
        transaction
        for transaction in bank_statement.transactions
        if "salary" in transaction.description.casefold()
        and (transaction.transaction_date.year,
             transaction.transaction_date.month) in covered_months
    ]

    unknown_transactions = [
        transaction
        for transaction in salary_transactions
        if transaction.transaction_type == "unknown"
    ]

    if unknown_transactions:
        return {
            "status": "review_required",
            "rule": "bank_salary_matching",
            "message": "Some salary-related transactions have an unknown transaction type.",
            "expected_salary": str(payslip.net_salary),
            "matched_transactions": [],
            "missing_months": [],
            "mismatched_transactions": [],
        }

    salary_credits = [
        transaction
        for transaction in salary_transactions
        if transaction.transaction_type == "credit"
    ]

    credits_by_month = {}

    for transaction in salary_credits:
        month_key = (
            transaction.transaction_date.year,
            transaction.transaction_date.month,
        )
        credits_by_month.setdefault(month_key, []).append(transaction)

    matched_transactions = []
    missing_months = []
    mismatched_transactions = []

    for year, month in covered_months:
        month_name = f"{year}-{month:02d}"
        monthly_credits = credits_by_month.get((year, month), [])

        if not monthly_credits:
            missing_months.append(month_name)
            continue

        if len(monthly_credits) > 1:
            return {
                "status": "review_required",
                "rule": "bank_salary_matching",
                "message": f"Multiple salary credits found in {month_name}. Manual review is required.",
                "expected_salary": str(payslip.net_salary),
                "matched_transactions": matched_transactions,
                "missing_months": missing_months,
                "mismatched_transactions": mismatched_transactions,
            }

        transaction = monthly_credits[0]

        if transaction.amount == payslip.net_salary:
            matched_transactions.append({
                "date": transaction.transaction_date.isoformat(),
                "month": month_name,
                "description": transaction.description,
                "amount": str(transaction.amount),
            })
        else:
            mismatched_transactions.append({
                "date": transaction.transaction_date.isoformat(),
                "month": month_name,
                "description": transaction.description,
                "expected_amount": str(payslip.net_salary),
                "actual_amount": str(transaction.amount),
            })

    if mismatched_transactions:
        status = "failed"
        message = "One or more salary credits do not match the payslip net salary."
    elif missing_months:
        status = "review_required"
        message = "Salary credits are missing for one or more statement months."
    else:
        status = "passed"
        message = "Monthly salary credits match the payslip net salary."

    return {
        "status": status,
        "rule": "bank_salary_matching",
        "message": message,
        "expected_salary": str(payslip.net_salary),
        "matched_transactions": matched_transactions,
        "missing_months": missing_months,
        "mismatched_transactions": mismatched_transactions,
    }
