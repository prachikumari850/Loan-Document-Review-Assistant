from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

class ApplicantUpdate(BaseModel):
    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
    )

    phone_number: str | None = Field(
        default=None,
        max_length=20,
    )

    date_of_birth: date | None = None
    
class ApplicantCreate(BaseModel):
    full_name: str = Field(
        min_length=2,
        max_length=150
    )

    phone_number: str | None = Field(
        default=None,
        max_length=20
    )

    date_of_birth: date | None = None


class ApplicantResponse(BaseModel):
    id: UUID
    full_name: str
    phone_number: str | None
    date_of_birth: date | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)