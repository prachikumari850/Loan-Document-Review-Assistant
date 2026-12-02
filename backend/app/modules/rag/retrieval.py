from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.models.document_chunk import DocumentChunk
from backend.app.integrations.embeddings import generate_embedding


def retrieve_relevant_chunks(
    db: Session,
    question: str,
    document_id: UUID | None = None,
    application_id: UUID | None = None,
    top_k: int = 5,
) -> list[dict]:
    """
    Retrieve relevant chunks with document-level source information.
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

    # Step 1: Generate the question embedding.
    question_embedding = generate_embedding(question)

    # Step 2: Calculate cosine distance.
    distance = DocumentChunk.embedding.cosine_distance(
        question_embedding
    )

    # Step 3: Join document metadata with retrieved chunks.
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

    # Step 4: Apply the requested search scope.
    if document_id is not None:
        statement = statement.where(
            DocumentChunk.document_id == document_id
        )

    if application_id is not None:
        statement = statement.where(
            Document.application_id == application_id
        )

    # Step 5: Retrieve the most relevant chunks.
    statement = (
        statement
        .order_by(distance)
        .limit(top_k)
    )

    results = db.execute(statement).all()

    # Step 6: Return evidence and document metadata.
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
