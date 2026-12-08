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
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.db.session import get_db 
from backend.app.models.application import Application
from backend.app.models.review_case import ReviewCase
from backend.app.models.verification_result import VerificationResult
from backend.app.models.user import User
from backend.app.core.dependencies import get_current_user, require_roles
from backend.app.models.document import Document
from backend.app.modules.documents.storage import save_uploaded_file
from backend.app.modules.documents.processing_service import process_document
from backend.app.models.document_extraction import DocumentExtraction
from backend.app.schemas.document import (
    DocumentResponse,
    DocumentExtractionResponse,
    DocumentStructuredExtractionResponse,
)
from backend.app.models.document_structured_extraction import (
    DocumentStructuredExtraction,
)

router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)

def ensure_document_access(
    document_id: UUID,
    current_user: User,
    db: Session,
):
    # Admin and Credit Officer can access all documents.
    if current_user.role in {"admin", "credit_officer"}:
        return

    # Only Reviewers can use assigned-document access.
    if current_user.role != "reviewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this document.",
        )

    # Check whether this document belongs to a review
    # case assigned to the logged-in Reviewer.
    assigned_review = db.execute(
        select(ReviewCase.id)
        .outerjoin(
            VerificationResult,
            ReviewCase.verification_result_id == VerificationResult.id,
        )
        .where(
            ReviewCase.assigned_reviewer_id == current_user.id,
            or_(
                ReviewCase.document_id == document_id,
                VerificationResult.payslip_document_id == document_id,
                VerificationResult.bank_statement_document_id == document_id,
                VerificationResult.identity_document_id == document_id,
            ),
        )
        .limit(1)
    ).scalar_one_or_none()

    if assigned_review is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This document is not assigned to you.",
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
    current_user: User = Depends(
        require_roles("admin", "credit_officer")
    ),
):
    application = db.get(Application, application_id)

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )

    if current_user.role == "reviewer":
        assigned_document = db.execute(
            select(ReviewCase.id)
            .outerjoin(
                VerificationResult,
                ReviewCase.verification_result_id == VerificationResult.id,
            )
            .where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                or_(
                    ReviewCase.document_id.in_(
                        select(Document.id).where(
                            Document.application_id == application_id
                        )
                    ),
                    VerificationResult.application_id == application_id,
                ),
            )
            .limit(1)
        ).scalar_one_or_none()

        if assigned_document is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to documents for this application.",
            )
    elif current_user.role not in {"admin", "credit_officer"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access these documents.",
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

    existing_document = db.execute(
        select(Document).where(
            Document.application_id == application_id,
            Document.sha256 == file_details["sha256"],
        ).limit(1)
    ).scalar_one_or_none()

    if existing_document:
        Path(file_details["storage_path"]).unlink(missing_ok=True)

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This file has already been uploaded for this application.",
        )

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

    except IntegrityError as error:
        db.rollback()

        Path(file_details["storage_path"]).unlink(missing_ok=True)

        constraint_name = getattr(
            getattr(error.orig, "diag", None),
            "constraint_name",
            None,
        )

        if constraint_name == "uq_documents_application_sha256":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This file has already been uploaded for this application.",
            )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database integrity error while saving document.",
        )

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
    current_user: User = Depends(
        require_roles("admin", "credit_officer")
    ),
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
    current_user: User = Depends(get_current_user),
):
    application = db.get(Application, application_id)

    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application not found.",
        )

    statement = select(Document).where(
        Document.application_id == application_id
    )

    # Admin and Credit Officer can see all documents.
    if current_user.role in {"admin", "credit_officer"}:
        pass

    # Reviewers can see only documents linked to their assignments.
    elif current_user.role == "reviewer":

        assigned_direct_documents = select(
            ReviewCase.document_id
        ).where(
            ReviewCase.assigned_reviewer_id == current_user.id,
            ReviewCase.document_id.is_not(None),
        )

        assigned_payslip_documents = (
            select(VerificationResult.payslip_document_id)
            .join(
                ReviewCase,
                ReviewCase.verification_result_id
                == VerificationResult.id,
            )
            .where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                VerificationResult.application_id == application_id,
                VerificationResult.payslip_document_id.is_not(None),
            )
        )

        assigned_bank_documents = (
            select(VerificationResult.bank_statement_document_id)
            .join(
                ReviewCase,
                ReviewCase.verification_result_id
                == VerificationResult.id,
            )
            .where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                VerificationResult.application_id == application_id,
                VerificationResult.bank_statement_document_id.is_not(None),
            )
        )

        assigned_identity_documents = (
            select(VerificationResult.identity_document_id)
            .join(
                ReviewCase,
                ReviewCase.verification_result_id
                == VerificationResult.id,
            )
            .where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                VerificationResult.application_id == application_id,
                VerificationResult.identity_document_id.is_not(None),
            )
        )

        statement = statement.where(
            or_(
                Document.id.in_(assigned_direct_documents),
                Document.id.in_(assigned_payslip_documents),
                Document.id.in_(assigned_bank_documents),
                Document.id.in_(assigned_identity_documents),
            )
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access these documents.",
        )

    documents = db.scalars(
        statement.order_by(Document.created_at.desc())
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
    current_user: User = Depends(
        require_roles("admin", "credit_officer")
    ),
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
    current_user: User = Depends(get_current_user),
):
    document = db.get(Document, document_id)

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    ensure_document_access(
        document_id=document_id,
        current_user=current_user,
        db=db,
    )

    return document


# --------------------------------------------------
# 6. GET DOCUMENT EXTRACTIONS
# --------------------------------------------------

@router.get(
    "/{document_id}/extractions",
    response_model=list[DocumentExtractionResponse],
)
def get_document_extractions(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = db.get(Document, document_id)

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    ensure_document_access(
        document_id=document_id,
        current_user=current_user,
        db=db,
    )

    extractions = db.scalars(
        select(DocumentExtraction)
        .where(
            DocumentExtraction.document_id == document_id
        )
        .order_by(DocumentExtraction.page_number.asc())
    ).all()

    return extractions

# --------------------------------------------------
# 7. GET STRUCTURED DOCUMENT EXTRACTION
# --------------------------------------------------

@router.get(
    "/{document_id}/structured-extraction",
    response_model=DocumentStructuredExtractionResponse | None,
)
def get_document_structured_extraction(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = db.get(Document, document_id)

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    ensure_document_access(
        document_id=document_id,
        current_user=current_user,
        db=db,
    )

    extraction = db.scalars(
        select(DocumentStructuredExtraction).where(
            DocumentStructuredExtraction.document_id == document_id
        )
    ).first()

    return extraction

# --------------------------------------------------
# 6. DELETE DOCUMENT
# --------------------------------------------------

@router.delete("/{document_id}")
def delete_document(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("admin", "credit_officer")
    ),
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
