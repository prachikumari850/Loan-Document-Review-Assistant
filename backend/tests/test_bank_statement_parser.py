from datetime import date
from decimal import Decimal

from backend.app.modules.documents.bank_statement_parser import (
    parse_bank_statement,
)


PDF_PATH = (
    "test_data/"
    "synthetic_bank_statement_aarav_mehta_jan_mar_2026.pdf"
)


def test_bank_statement_metadata():
    result = parse_bank_statement(PDF_PATH)
    extraction = result["extraction"]

    assert extraction.bank_name == "SAMPLE NATIONAL BANK"
    assert extraction.account_last_four == "4321"
    assert extraction.statement_start_date == date(2026, 1, 1)
    assert extraction.statement_end_date == date(2026, 3, 31)
    assert extraction.opening_balance == Decimal("15000.00")


def test_bank_statement_transaction_count():
    result = parse_bank_statement(PDF_PATH)

    assert result["total_transactions"] == 9


def test_salary_credits_are_identified_correctly():
    result = parse_bank_statement(PDF_PATH)

    salary_transactions = [
        transaction
        for transaction in result["extraction"].transactions
        if "salary" in transaction.description.casefold()
    ]

    assert len(salary_transactions) == 3

    for transaction in salary_transactions:
        assert transaction.transaction_type == "credit"
        assert transaction.amount == Decimal("58500.00")

    assert [
        transaction.transaction_date
        for transaction in salary_transactions
    ] == [
        date(2026, 1, 30),
        date(2026, 2, 27),
        date(2026, 3, 31),
    ]


def test_debit_transactions_are_identified_correctly():
    result = parse_bank_statement(PDF_PATH)

    debit_transactions = [
        transaction
        for transaction in result["extraction"].transactions
        if transaction.transaction_type == "debit"
    ]

    assert len(debit_transactions) == 6


def test_reconciliation_has_no_issues():
    result = parse_bank_statement(PDF_PATH)

    assert result["reconciliation_issues"] == []


def test_watermark_is_not_in_transaction_description():
    result = parse_bank_statement(PDF_PATH)

    rent_transaction = next(
        transaction
        for transaction in result["extraction"].transactions
        if transaction.transaction_date == date(2026, 2, 3)
    )

    assert rent_transaction.description == "Rent transfer"
