from uuid import UUID
from sqlalchemy import or_
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.document import Document
from backend.app.models.application import Application
from backend.app.modules.rag.answer import generate_rag_answer
from backend.app.models.review_case import ReviewCase
from backend.app.models.verification_result import VerificationResult
from backend.app.models.user import User
from backend.app.core.dependencies import get_current_user

router = APIRouter(
    prefix="/assistant",
    tags=["RAG Assistant"],
)


class RAGQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    document_id: UUID | None = None
    application_id: UUID | None = None

    @model_validator(mode="after")
    def validate_search_scope(self):
        if (self.document_id is None) == (self.application_id is None):
            raise ValueError(
                "Provide exactly one of document_id or application_id."
            )

        if not self.question.strip():
            raise ValueError("Question cannot be empty.")

        return self

@router.post("/ask")
def ask_question(
    request: RAGQuestionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Check document-level search.
    if request.document_id is not None:
        document = db.query(Document).filter(
            Document.id == request.document_id
        ).first()

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found.",
            )

        # Reviewer can access only documents assigned to them.
        if current_user.role == "reviewer":
            assigned_case = (
                db.query(ReviewCase.id)
                .outerjoin(
                    VerificationResult,
                    ReviewCase.verification_result_id == VerificationResult.id,
                )
                .filter(
                    ReviewCase.assigned_reviewer_id == current_user.id,
                    or_(
                        ReviewCase.document_id == request.document_id,
                        VerificationResult.payslip_document_id == request.document_id,
                        VerificationResult.bank_statement_document_id == request.document_id,
                        VerificationResult.identity_document_id == request.document_id,
                    ),
                )
                .first()
            )

            if not assigned_case:
                raise HTTPException(
                    status_code=403,
                    detail="You do not have access to this document.",
                )

    # Check application-level search.
    if request.application_id is not None:
        application = db.query(Application).filter(
            Application.id == request.application_id
        ).first()

        if application is None:
            raise HTTPException(
                status_code=404,
                detail="Application not found.",
            )

        # Reviewer must have at least one case assigned
        # within this application.
        if current_user.role == "reviewer":
            assigned_case = (
                db.query(ReviewCase.id)
                .outerjoin(
                    VerificationResult,
                    ReviewCase.verification_result_id == VerificationResult.id,
                )
                .filter(
                    ReviewCase.assigned_reviewer_id == current_user.id,
                    or_(
                        ReviewCase.document_id.in_(
                            db.query(Document.id).filter(
                                Document.application_id == request.application_id
                            )
                        ),
                        VerificationResult.application_id == request.application_id,
                    ),
                )
                .first()
            )

            if not assigned_case:
                raise HTTPException(
                    status_code=403,
                    detail="You do not have access to this application.",
                )

    # Reject any unsupported role.
    if current_user.role not in ["admin", "credit_officer", "reviewer"]:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to use the assistant.",
        )

    try:
        result = generate_rag_answer(
            db=db,
            question=request.question,
            document_id=request.document_id,
            application_id=request.application_id,
            top_k=5,
            current_user=current_user,
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        )
