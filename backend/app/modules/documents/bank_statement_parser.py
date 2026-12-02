import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pymupdf

from backend.app.schemas.bank_statement import (
    BankStatementExtraction,
    BankTransaction,
)


# Column boundaries for the current synthetic PDF layout.
DATE_MAX_X = 110
DESCRIPTION_MAX_X = 270
REFERENCE_MAX_X = 360
DEBIT_MAX_X = 430

ROW_Y_TOLERANCE = 2.5


def parse_money(value: str) -> Decimal:
    """Convert a formatted monetary value into Decimal."""

    cleaned = value.replace(",", "").strip()

    try:
        amount = Decimal(cleaned)
    except InvalidOperation as error:
        raise ValueError(
            f"Invalid monetary value: {value}"
        ) from error

    if not amount.is_finite():
        raise ValueError(f"Invalid monetary value: {value}")

    return amount


def group_words_into_rows(words: list) -> list[list]:
    """Group PDF words that belong to the same visual row."""

    sorted_words = sorted(
        words,
        key=lambda word: (word[1], word[0]),
    )

    rows = []

    for word in sorted_words:
        y_position = word[1]

        matching_row = None

        for row in rows:
            row_y = row[0][1]

            if abs(y_position - row_y) <= ROW_Y_TOLERANCE:
                matching_row = row
                break

        if matching_row is None:
            rows.append([word])
        else:
            matching_row.append(word)

    return [
        sorted(row, key=lambda word: word[0])
        for row in rows
    ]


def get_row_text(words: list, min_x: float, max_x: float) -> str:
    """Return text found inside a horizontal column range."""

    selected = [
        word[4]
        for word in words
        if min_x <= word[0] < max_x
    ]

    return " ".join(selected).strip()


def extract_row_date(words: list):
    """Extract a date from the date column."""

    date_text = get_row_text(
        words,
        0,
        DATE_MAX_X,
    )

    try:
        return datetime.strptime(
            date_text,
            "%d %b %Y",
        ).date()
    except ValueError:
        return None


def extract_statement_metadata(text: str) -> dict:
    """Extract statement-level information from PDF text."""

    bank_match = re.search(
        r"^([A-Z][A-Z ]+BANK)\s*[—-]",
        text,
        re.MULTILINE,
    )

    account_match = re.search(
        r"Account number\s+X*(\d{4})",
        text,
        re.IGNORECASE,
    )

    period_match = re.search(
        r"Statement period:\s*(\d{1,2}\s+[A-Za-z]+\s+\d{4})"
        r"\s*[–-]\s*"
        r"(\d{1,2}\s+[A-Za-z]+\s+\d{4})",
        text,
    )

    start_date = None
    end_date = None

    if period_match:
        start_date = datetime.strptime(
            period_match.group(1),
            "%d %B %Y",
        ).date()

        end_date = datetime.strptime(
            period_match.group(2),
            "%d %B %Y",
        ).date()

    return {
        "bank_name": (
            bank_match.group(1).strip()
            if bank_match
            else None
        ),
        "account_last_four": (
            account_match.group(1)
            if account_match
            else None
        ),
        "statement_start_date": start_date,
        "statement_end_date": end_date,
    }


def parse_bank_statement(pdf_path: str) -> dict:
    """
    Parse the current synthetic bank statement PDF layout.

    Transaction direction is determined by comparing
    consecutive running balances with the transaction amount.
    """

    file_path = Path(pdf_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Bank statement not found: {file_path}"
        )

    if file_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF bank statements are supported.")

    document = pymupdf.open(str(file_path))

    try:
        if document.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")

        if len(document) == 0:
            raise ValueError("The PDF contains no pages.")

        full_text = "\n".join(
            page.get_text("text")
            for page in document
        )

        metadata = extract_statement_metadata(full_text)

        opening_balance = None
        previous_balance = None
        transactions = []
        reconciliation_issues = []

        for page_number, page in enumerate(document, start=1):
            words = page.get_text("words")

            rows = group_words_into_rows(words)

            for row in rows:
                transaction_date = extract_row_date(row)

                if transaction_date is None:
                    continue

                description = get_row_text(
                    row,
                    DATE_MAX_X,
                    DESCRIPTION_MAX_X,
                )

                # Remove the synthetic PDF watermark if it overlaps a transaction row.
                description = " ".join(
                    word
                    for word in description.split()
                    if word.casefold() != "synthetic"
                )

                reference = get_row_text(
                    row,
                    DESCRIPTION_MAX_X,
                    REFERENCE_MAX_X,
                )

                debit_amount_text = get_row_text(
                    row,
                    DESCRIPTION_MAX_X + 90,
                    DEBIT_MAX_X,
                )

                balance_text = get_row_text(
                    row,
                    DEBIT_MAX_X,
                    600,
                )

                # This statement displays the opening balance
                # in the balance column, without a transaction amount.
                if description.casefold() == "opening balance":
                    if not balance_text:
                        reconciliation_issues.append({
                            "page": page_number,
                            "date": str(transaction_date),
                            "issue": "Opening balance is missing.",
                        })
                        continue

                    opening_balance = parse_money(balance_text)
                    previous_balance = opening_balance
                    continue

                if not debit_amount_text or not balance_text:
                    reconciliation_issues.append({
                        "page": page_number,
                        "date": str(transaction_date),
                        "description": description,
                        "issue": "Transaction amount or balance is missing.",
                    })
                    continue

                amount = parse_money(debit_amount_text)
                current_balance = parse_money(balance_text)

                if amount <= 0:
                    reconciliation_issues.append({
                        "page": page_number,
                        "date": str(transaction_date),
                        "description": description,
                        "issue": "Transaction amount must be positive.",
                    })
                    continue

                transaction_type = "unknown"

                if previous_balance is not None:
                    balance_change = current_balance - previous_balance

                    if balance_change == amount:
                        transaction_type = "credit"

                    elif balance_change == -amount:
                        transaction_type = "debit"

                    else:
                        reconciliation_issues.append({
                            "page": page_number,
                            "date": str(transaction_date),
                            "description": description,
                            "issue": (
                                "Transaction amount does not match "
                                "the running balance change."
                            ),
                            "amount": str(amount),
                            "previous_balance": str(previous_balance),
                            "current_balance": str(current_balance),
                        })

                transactions.append(
                    BankTransaction(
                        transaction_date=transaction_date,
                        description=description,
                        transaction_type=transaction_type,
                        amount=amount,
                        balance=current_balance,
                    )
                )

                previous_balance = current_balance

        closing_balance = (
            transactions[-1].balance
            if transactions
            else None
        )

        extraction = BankStatementExtraction(
            **metadata,
            opening_balance=opening_balance,
            closing_balance=closing_balance,
            transactions=transactions,
        )

        return {
            "file_name": file_path.name,
            "extraction": extraction,
            "reconciliation_issues": reconciliation_issues,
            "total_transactions": len(transactions),
            "opening_balance": opening_balance,
            "closing_balance": closing_balance,
        }

    finally:
        document.close()
