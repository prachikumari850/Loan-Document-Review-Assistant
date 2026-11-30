from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ApplicationCreate(BaseModel):

    applicant_id: UUID

    loan_type: str = Field(
        min_length=2,
        max_length=50,
    )

    requested_amount: Decimal = Field(
        gt=0,
        max_digits=14,
        decimal_places=2,
    )


class ApplicationUpdate(BaseModel):

    loan_type: str | None = Field(
        default=None,
        min_length=2,
        max_length=50,
    )

    requested_amount: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=14,
        decimal_places=2,
    )


class ApplicationResponse(BaseModel):

    id: UUID
    applicant_id: UUID
    loan_type: str
    requested_amount: Decimal
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)