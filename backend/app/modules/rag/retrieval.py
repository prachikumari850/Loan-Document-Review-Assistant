from uuid import UUID

from sqlalchemy import select, union
from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.models.document_chunk import DocumentChunk
from backend.app.models.review_case import ReviewCase
from backend.app.models.verification_result import VerificationResult
from backend.app.integrations.embeddings import generate_query_embedding
from backend.app.models.user import User

ALLOWED_DOCUMENT_TYPES = {
    "payslip",
    "bank_statement",
    "pan",
    "aadhaar",
    "identity_profile",
    "other",
}

def retrieve_relevant_chunks(
    db: Session,
    question: str,
    document_id: UUID | None = None,
    application_id: UUID | None = None,
    top_k: int = 5,
    document_types: list[str] | None = None,
    current_user: User | None = None,
) -> list[dict]:
    """
    Retrieve relevant chunks with optional document-type filtering.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    if document_id is not None and application_id is not None:
        raise ValueError(
            "Provide either document_id or application_id, not both."
        )

    if document_id is None and application_id is None:
        raise ValueError(
            "A document_id or application_id is required."
        )

    # Step 1: Validate optional document-type filters.
    if document_types is not None:
        document_types = [
            document_type.strip().lower()
            for document_type in document_types
            if document_type and document_type.strip()
        ]

        if not document_types:
            raise ValueError(
                "At least one valid document type is required."
            )

        invalid_types = set(document_types) - ALLOWED_DOCUMENT_TYPES

        if invalid_types:
            raise ValueError(
                f"Invalid document types: {sorted(invalid_types)}"
            )

        document_types = list(set(document_types))

    # Step 2: Generate the question embedding.
    question_embedding = generate_query_embedding(question)

    # Step 3: Calculate cosine distance.
    distance = DocumentChunk.embedding.cosine_distance(
        question_embedding
    )

    # Step 4: Join document metadata with retrieved chunks.
    statement = (
        select(
            DocumentChunk,
            Document.document_type,
            Document.original_filename,
            distance.label("distance"),
        )
        .join(
            Document,
            Document.id == DocumentChunk.document_id,
        )
    )

    # Step 5: Apply the requested search scope.
    if document_id is not None:
        statement = statement.where(
            DocumentChunk.document_id == document_id
        )

    if application_id is not None:
        statement = statement.where(
            Document.application_id == application_id
        )

    # Step 6: Restrict Reviewer results to assigned documents.
    if current_user is not None and current_user.role == "reviewer":

        assigned_document_ids = union(
            # Directly assigned documents.
            select(ReviewCase.document_id).where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                ReviewCase.document_id.is_not(None),
            ),

            # Payslips linked to assigned verification results.
            select(VerificationResult.payslip_document_id)
            .join(
                ReviewCase,
                ReviewCase.verification_result_id == VerificationResult.id,
            )
            .where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                VerificationResult.payslip_document_id.is_not(None),
            ),

            # Bank statements linked to assigned verification results.
            select(VerificationResult.bank_statement_document_id)
            .join(
                ReviewCase,
                ReviewCase.verification_result_id == VerificationResult.id,
            )
            .where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                VerificationResult.bank_statement_document_id.is_not(None),
            ),

            # Identity documents linked to assigned verification results.
            select(VerificationResult.identity_document_id)
            .join(
                ReviewCase,
                ReviewCase.verification_result_id == VerificationResult.id,
            )
            .where(
                ReviewCase.assigned_reviewer_id == current_user.id,
                VerificationResult.identity_document_id.is_not(None),
            ),
        )

        statement = statement.where(
            DocumentChunk.document_id.in_(assigned_document_ids)
        )

    # Step 6: Apply optional document-type filtering.
    if document_types is not None:
        statement = statement.where(
            Document.document_type.in_(document_types)
        )

    # Step 7: Retrieve the most relevant chunks.
    statement = (
        statement
        .order_by(distance)
        .limit(top_k)
    )

    results = db.execute(statement).all()

    # Step 8: Return evidence and document metadata.
    retrieved_chunks = []

    for chunk, document_type, original_filename, cosine_distance in results:
        retrieved_chunks.append({
            "chunk_id": chunk.id,
            "document_id": chunk.document_id,
            "document_type": document_type,
            "original_filename": original_filename,
            "chunk_index": chunk.chunk_index,
            "content": chunk.content,
            "page_number": chunk.page_number,
            "similarity_score": 1 - float(cosine_distance),
        })

    return retrieved_chunks
