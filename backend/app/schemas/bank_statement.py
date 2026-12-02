from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BankTransaction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_date: date

    description: str

    transaction_type: Literal["credit", "debit", "unknown"]

    amount: Decimal = Field(gt=0)

    balance: Decimal | None = Field(default=None, ge=0)

class BankStatementExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bank_name: str | None = None
    account_last_four: str | None = None
    statement_start_date: date | None = None
    statement_end_date: date | None = None
    opening_balance: Decimal | None = Field(default=None, ge=0)
    closing_balance: Decimal | None = Field(default=None, ge=0)
    transactions: list[BankTransaction] = Field(default_factory=list)