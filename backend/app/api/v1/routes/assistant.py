from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.models.document import Document
from backend.app.modules.rag.answer import generate_rag_answer


router = APIRouter(
    prefix="/assistant",
    tags=["RAG Assistant"],
)


class RAGQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)
    document_id: UUID


@router.post("/ask")
def ask_question(
    request: RAGQuestionRequest,
    db: Session = Depends(get_db),
):
    # Step 1: Check whether the document exists.
    document = db.query(Document).filter(
        Document.id == request.document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    # Step 2: Generate an answer using RAG.
    try:
        result = generate_rag_answer(
            db=db,
            question=request.question,
            document_id=request.document_id,
            top_k=5,
        )

        return {
            "question": result["question"],
            "answer": result["answer"],
            "sources": result["sources"],
        }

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
