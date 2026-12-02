from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.document_chunk import DocumentChunk
from backend.app.integrations.embeddings import generate_embedding


def retrieve_relevant_chunks(
    db: Session,
    question: str,
    document_id: UUID | None = None,
    top_k: int = 5,
) -> list[dict]:
    """
    Retrieve document chunks most relevant to a question
    using PostgreSQL cosine distance.

    Args:
        db: SQLAlchemy database session.
        question: User's question.
        document_id: Optional document ID to restrict search.
        top_k: Maximum number of chunks to retrieve.

    Returns:
        Relevant chunks with similarity scores and source details.
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    # Step 1: Convert the question into an embedding.
    question_embedding = generate_embedding(question)

    # Step 2: Calculate cosine distance in PostgreSQL.
    distance = DocumentChunk.embedding.cosine_distance(
        question_embedding
    )

    statement = select(
        DocumentChunk,
        distance.label("distance"),
    )

    # Step 3: Optionally restrict search to one document.
    if document_id is not None:
        statement = statement.where(
            DocumentChunk.document_id == document_id
        )

    # Step 4: Retrieve the nearest chunks.
    statement = (
        statement
        .order_by(distance)
        .limit(top_k)
    )

    results = db.execute(statement).all()

    # Step 5: Format the results.
    retrieved_chunks = []

    for chunk, cosine_distance in results:
        retrieved_chunks.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "page_number": chunk.page_number,
                "similarity_score": 1 - float(cosine_distance),
            }
        )

    return retrieved_chunks
