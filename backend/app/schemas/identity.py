from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IdentityExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(
        default=None,
        description="Full name exactly as shown in the identity document."
    )

    date_of_birth: date | None = Field(
        default=None,
        description="Date of birth in YYYY-MM-DD format."
    )

    document_type: Literal[
        "PAN",
        "AADHAAR",
        "IDENTITY_PROFILE",
        "OTHER"
    ] | None = Field(
        default=None,
        description="Type of identity document being processed."
    )

    pan_reference_masked: str | None = Field(
        default=None,
        description="Masked PAN reference only. Never store a full PAN number."
    )

    aadhaar_reference_masked: str | None = Field(
        default=None,
        description="Masked Aadhaar reference only. Never store a full Aadhaar number."
    )

    full_name_evidence: str | None = Field(
        default=None,
        description="Text from the document supporting the extracted full name."
    )

    date_of_birth_evidence: str | None = Field(
        default=None,
        description="Text from the document supporting the extracted date of birth."
    )
