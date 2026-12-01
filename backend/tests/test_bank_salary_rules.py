from datetime import date
from decimal import Decimal

from backend.app.schemas.extraction import PayslipExtraction
from backend.app.schemas.bank_statement import (
    BankStatementExtraction,
    BankTransaction,
)
from backend.app.modules.verification.bank_rules import (
    verify_bank_salary,
)


def create_payslip(net_salary=Decimal("58500.00")):
    return PayslipExtraction(
        employee_name="Aarav Mehta",
        gross_salary=Decimal("70000.00"),
        total_deductions=Decimal("11500.00"),
        net_salary=net_salary,
    )


def create_bank_statement(
    transactions=None,
):
    return BankStatementExtraction(
        bank_name="SAMPLE NATIONAL BANK",
        account_last_four="4321",
        statement_start_date=date(2026, 1, 1),
        statement_end_date=date(2026, 3, 31),
        opening_balance=Decimal("15000.00"),
        transactions=transactions or [
            BankTransaction(
                transaction_date=date(2026, 1, 30),
                description="Salary credit - NORTHSTAR ANALYTICS",
                transaction_type="credit",
                amount=Decimal("58500.00"),
                balance=Decimal("73500.00"),
            ),
            BankTransaction(
                transaction_date=date(2026, 2, 27),
                description="Salary credit - NORTHSTAR ANALYTICS",
                transaction_type="credit",
                amount=Decimal("58500.00"),
                balance=Decimal("132000.00"),
            ),
            BankTransaction(
                transaction_date=date(2026, 3, 31),
                description="Salary credit - NORTHSTAR ANALYTICS",
                transaction_type="credit",
                amount=Decimal("58500.00"),
                balance=Decimal("190500.00"),
            ),
        ],
    )


def test_all_monthly_salary_credits_match():
    result = verify_bank_salary(
        create_payslip(),
        create_bank_statement(),
    )

    assert result["status"] == "passed"
    assert len(result["matched_transactions"]) == 3
    assert result["missing_months"] == []
    assert result["mismatched_transactions"] == []


def test_incorrect_salary_amount_fails():
    transactions = [
        BankTransaction(
            transaction_date=date(2026, 1, 30),
            description="Salary credit",
            transaction_type="credit",
            amount=Decimal("55000.00"),
            balance=Decimal("70000.00"),
        ),
        BankTransaction(
            transaction_date=date(2026, 2, 27),
            description="Salary credit",
            transaction_type="credit",
            amount=Decimal("58500.00"),
            balance=Decimal("128500.00"),
        ),
        BankTransaction(
            transaction_date=date(2026, 3, 31),
            description="Salary credit",
            transaction_type="credit",
            amount=Decimal("58500.00"),
            balance=Decimal("187000.00"),
        ),
    ]

    result = verify_bank_salary(
        create_payslip(),
        create_bank_statement(transactions),
    )

    assert result["status"] == "failed"
    assert len(result["mismatched_transactions"]) == 1
    assert result["mismatched_transactions"][0]["month"] == "2026-01"


def test_missing_monthly_salary_credit_requires_review():
    transactions = [
        BankTransaction(
            transaction_date=date(2026, 1, 30),
            description="Salary credit",
            transaction_type="credit",
            amount=Decimal("58500.00"),
            balance=Decimal("73500.00"),
        ),
        BankTransaction(
            transaction_date=date(2026, 3, 31),
            description="Salary credit",
            transaction_type="credit",
            amount=Decimal("58500.00"),
            balance=Decimal("132000.00"),
        ),
    ]

    result = verify_bank_salary(
        create_payslip(),
        create_bank_statement(transactions),
    )

    assert result["status"] == "review_required"
    assert result["missing_months"] == ["2026-02"]


def test_missing_payslip_net_salary_requires_review():
    result = verify_bank_salary(
        create_payslip(net_salary=None),
        create_bank_statement(),
    )

    assert result["status"] == "review_required"
    assert result["expected_salary"] is None


def test_non_positive_payslip_salary_fails():
    result = verify_bank_salary(
        create_payslip(net_salary=Decimal("0")),
        create_bank_statement(),
    )

    assert result["status"] == "failed"


def test_unknown_salary_transaction_type_requires_review():
    transactions = [
        BankTransaction(
            transaction_date=date(2026, 1, 30),
            description="Salary credit",
            transaction_type="unknown",
            amount=Decimal("58500.00"),
            balance=Decimal("73500.00"),
        )
    ]

    result = verify_bank_salary(
        create_payslip(),
        create_bank_statement(transactions),
    )

    assert result["status"] == "review_required"
