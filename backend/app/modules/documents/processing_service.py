from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.models.document_extraction import DocumentExtraction
from backend.app.modules.documents.text_extractor import (
    extract_document_text,
)


def process_document(
    db: Session,
    document_id: UUID,
) -> dict:
    """
    Retrieve a document, extract its text, and save
    the extracted text page by page in PostgreSQL.
    """

    # 1. Find the document in PostgreSQL
    document = db.get(Document, document_id)

    if document is None:
        raise ValueError(
            f"Document not found: {document_id}"
        )

    # 2. Find the physical file
    file_path = Path(document.storage_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Stored document file not found: {file_path}"
        )

    # 3. Check supported file type
    if document.content_type != "application/pdf":
        raise ValueError(
            "Text extraction currently supports PDF documents only."
        )

    try:
        # 4. Extract text from the PDF
        extraction_result = extract_document_text(
            pdf_path=str(file_path),
        )

        # 5. Remove previous extraction results.
        # This allows us to process the same document again.
        db.query(DocumentExtraction).filter(
            DocumentExtraction.document_id == document.id
        ).delete(synchronize_session=False)

        # 6. Save each page separately
        for page in extraction_result["pages"]:

            extraction = DocumentExtraction(
                document_id=document.id,
                page_number=page["page_number"],
                extracted_text=page["text"],
                extraction_method=page["extraction_method"],
            )

            db.add(extraction)

        # 7. Save all page records in one transaction
        db.commit()

        # 8. Return processing information
        return {
            "document_id": str(document.id),
            "application_id": str(document.application_id),
            "document_type": document.document_type,
            "original_filename": document.original_filename,
            "total_pages": extraction_result["total_pages"],
            "pages_with_text": extraction_result["pages_with_text"],
            "saved_pages": len(extraction_result["pages"]),
            "status": "processed",
            "pages": extraction_result["pages"],
        }

    except Exception:
        db.rollback()
        raise
