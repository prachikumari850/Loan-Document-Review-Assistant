from datetime import date
from decimal import Decimal

from backend.app.schemas.bank_statement import (
    BankStatementExtraction,
    BankTransaction,
)


def test_bank_transaction_schema():
    transaction = BankTransaction(
        transaction_date=date(2026, 3, 31),
        description="SALARY NORTHSTAR ANALYTICS",
        transaction_type="credit",
        amount=Decimal("58500.00"),
        balance=Decimal("138450.00"),
    )

    assert transaction.amount == Decimal("58500.00")
    assert transaction.transaction_type == "credit"


def test_bank_statement_schema():
    statement = BankStatementExtraction(
        bank_name="Sample National Bank",
        account_last_four="4321",
        statement_start_date=date(2026, 1, 1),
        statement_end_date=date(2026, 3, 31),
        transactions=[
            BankTransaction(
                transaction_date=date(2026, 3, 31),
                description="SALARY NORTHSTAR ANALYTICS",
                transaction_type="credit",
                amount=Decimal("58500.00"),
                balance=Decimal("138450.00"),
            )
        ],
    )

    assert statement.bank_name == "Sample National Bank"
    assert len(statement.transactions) == 1
    assert statement.transactions[0].amount == Decimal("58500.00")
