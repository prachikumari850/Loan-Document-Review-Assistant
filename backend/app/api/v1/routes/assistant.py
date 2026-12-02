from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.document import Document
from backend.app.models.application import Application
from backend.app.modules.rag.answer import generate_rag_answer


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

    try:
        result = generate_rag_answer(
            db=db,
            question=request.question,
            document_id=request.document_id,
            application_id=request.application_id,
            top_k=5,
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
