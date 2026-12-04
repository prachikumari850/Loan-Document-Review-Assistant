import json
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.models.document_extraction import DocumentExtraction
from backend.app.models.document_structured_extraction import (
    DocumentStructuredExtraction,
)
from backend.app.modules.documents.text_extractor import (
    extract_document_text,
)
from backend.app.modules.documents.bank_statement_parser import (
    parse_bank_statement,
)
from backend.app.integrations.ollama import (
    extract_payslip_fields,
    extract_identity_fields,
)


def process_document(
    db: Session,
    document_id: UUID,
) -> dict:
    document = db.get(Document, document_id)

    if document is None:
        raise ValueError(f"Document not found: {document_id}")

    file_path = Path(document.storage_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Stored document file not found: {file_path}"
        )

    if document.content_type != "application/pdf":
        raise ValueError(
            "Text extraction currently supports PDF documents only."
        )

    try:
        extraction_result = extract_document_text(
            pdf_path=str(file_path),
        )

        pages = extraction_result["pages"]

        db.query(DocumentExtraction).filter(
            DocumentExtraction.document_id == document.id
        ).delete(synchronize_session=False)

        for page in pages:
            db.add(
                DocumentExtraction(
                    document_id=document.id,
                    page_number=page["page_number"],
                    extracted_text=page["text"],
                    extraction_method=page["extraction_method"],
                )
            )

        document_text = "\n\n".join(
            page["text"] for page in pages
        ).strip()

        document_type = document.document_type.lower()

        structured_data = None
        extraction_method = None
        extraction_status = "completed"

        if document_type == "payslip":
            result = extract_payslip_fields(document_text)

            structured_data = result.model_dump(mode="json")
            extraction_method = "ollama"

        elif document_type == "bank_statement":
            result = parse_bank_statement(str(file_path))

            structured_data = {
                "extraction": result["extraction"].model_dump(
                    mode="json"
                ),
                "reconciliation_issues": result[
                    "reconciliation_issues"
                ],
                "total_transactions": result["total_transactions"],
                "opening_balance": (
                    str(result["opening_balance"])
                    if result["opening_balance"] is not None
                    else None
                ),
                "closing_balance": (
                    str(result["closing_balance"])
                    if result["closing_balance"] is not None
                    else None
                ),
            }

            extraction_method = "pymupdf_parser"

        elif document_type in {
            "pan",
            "aadhaar",
            "identity_profile",
        }:
            result = extract_identity_fields(
                document_text=document_text,
                expected_document_type=document_type,
            )

            structured_data = result.model_dump(mode="json")
            extraction_method = "ollama"

        elif document_type == "other":
            extraction_status = "not_supported"

        if structured_data is not None:
            db.query(DocumentStructuredExtraction).filter(
                DocumentStructuredExtraction.document_id == document.id
            ).delete(synchronize_session=False)

            db.add(
                DocumentStructuredExtraction(
                    document_id=document.id,
                    extraction_status=extraction_status,
                    extracted_data=json.dumps(structured_data),
                    extraction_method=extraction_method,
                )
            )

        document.status = (
            "processed"
            if extraction_status == "completed"
            else "review_required"
        )

        db.commit()
        db.refresh(document)

        return {
            "document_id": str(document.id),
            "application_id": str(document.application_id),
            "document_type": document.document_type,
            "original_filename": document.original_filename,
            "total_pages": extraction_result["total_pages"],
            "pages_with_text": extraction_result["pages_with_text"],
            "saved_pages": len(pages),
            "status": document.status,
            "structured_extraction_status": extraction_status,
            "extraction_method": extraction_method,
            "structured_data": structured_data,
            "pages": pages,
        }

    except Exception:
        db.rollback()
        raise
