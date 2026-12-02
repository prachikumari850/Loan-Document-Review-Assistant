from pathlib import Path
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.application import Application
from backend.app.models.document import Document
from backend.app.schemas.document import DocumentResponse
from backend.app.modules.documents.storage import save_uploaded_file
from backend.app.modules.documents.processing_service import process_document


router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)


# --------------------------------------------------
# 1. UPLOAD DOCUMENT
# --------------------------------------------------

@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    application_id: UUID = Form(...),
    document_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    application = db.get(Application, application_id)

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )

    document_type = document_type.strip().lower()

    allowed_document_types = {
        "payslip",
        "bank_statement",
        "pan",
        "aadhaar",
        "identity_profile",
        "other",
    }

    if document_type not in allowed_document_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document type.",
        )

    file_details = await save_uploaded_file(file)

    document = Document(
        application_id=application_id,
        document_type=document_type,
        original_filename=file_details["original_filename"],
        stored_filename=file_details["stored_filename"],
        storage_path=file_details["storage_path"],
        content_type=file_details["content_type"],
        file_size_bytes=file_details["file_size_bytes"],
        sha256=file_details["sha256"],
        status="uploaded",
    )

    try:
        db.add(document)
        db.commit()
        db.refresh(document)

        return document

    except SQLAlchemyError:
        db.rollback()

        Path(file_details["storage_path"]).unlink(missing_ok=True)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save document metadata.",
        )


# --------------------------------------------------
# 2. GET ALL DOCUMENTS
# --------------------------------------------------

@router.get(
    "/",
    response_model=list[DocumentResponse],
)
def get_all_documents(
    db: Session = Depends(get_db),
):
    documents = db.scalars(
        select(Document).order_by(Document.created_at.desc())
    ).all()

    return documents


# --------------------------------------------------
# 3. GET DOCUMENTS BY APPLICATION ID
# --------------------------------------------------

@router.get(
    "/applications/{application_id}/documents",
    response_model=list[DocumentResponse],
)
def get_application_documents(
    application_id: UUID,
    db: Session = Depends(get_db),
):
    application = db.get(Application, application_id)

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )

    documents = db.scalars(
        select(Document)
        .where(Document.application_id == application_id)
        .order_by(Document.created_at.desc())
    ).all()

    return documents


# --------------------------------------------------
# 4. PROCESS DOCUMENT
# --------------------------------------------------

@router.post(
    "/{document_id}/process",
)
def process_uploaded_document(
    document_id: UUID,
    db: Session = Depends(get_db),
):
    # Check whether the document exists
    document = db.get(Document, document_id)

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    try:
        # Call the document processing service
        result = process_document(
            db=db,
            document_id=document_id,
        )

        return result

    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored document file not found.",
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        )

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while processing the document.",
        )


# --------------------------------------------------
# 5. GET DOCUMENT BY ID
# --------------------------------------------------

@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
)
def get_document(
    document_id: UUID,
    db: Session = Depends(get_db),
):
    document = db.get(Document, document_id)

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    return document


# --------------------------------------------------
# 6. DELETE DOCUMENT
# --------------------------------------------------

@router.delete("/{document_id}")
def delete_document(
    document_id: UUID,
    db: Session = Depends(get_db),
):
    document = db.get(Document, document_id)

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    file_path = Path(document.storage_path)

    try:
        db.delete(document)
        db.commit()

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete document metadata.",
        )

    # Remove the physical file after the database deletion.
    try:
        file_path.unlink(missing_ok=True)
        file_deleted = True

    except OSError:
        file_deleted = False

    return {
        "message": "Document metadata deleted successfully.",
        "document_id": str(document_id),
        "file_deleted": file_deleted,
    }
