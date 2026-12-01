from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SalaryVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payslip_document_id: UUID
    bank_statement_document_id: UUID
    identity_document_id: UUID | None = None
