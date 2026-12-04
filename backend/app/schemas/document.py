from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    id: UUID
    application_id: UUID
    document_type: str
    original_filename: str
    content_type: str
    file_size_bytes: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentExtractionResponse(BaseModel):
    id: UUID
    document_id: UUID
    page_number: int
    extracted_text: str
    extraction_method: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class DocumentStructuredExtractionResponse(BaseModel):
    id: UUID
    document_id: UUID
    extraction_status: str
    extracted_data: str
    extraction_method: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)