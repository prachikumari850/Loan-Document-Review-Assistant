from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.document_chunk import DocumentChunk
from backend.app.modules.rag.chunking import chunk_text
from backend.app.integrations.embeddings import generate_embedding


def ingest_document_pages(
    db: Session,
    document_id: UUID,
    pages: list[tuple[int, str]],
) -> int:
    """
    Split document pages into chunks, generate embeddings,
    and save the chunks in PostgreSQL.

    Args:
        db: SQLAlchemy database session.
        document_id: ID of the source document.
        pages: List of (page_number, extracted_text) tuples.

    Returns:
        Number of chunks saved.
    """

    if not pages:
        raise ValueError("No document pages were provided.")

    prepared_chunks = []
    global_chunk_index = 0

    # Step 1: Split every page into chunks.
    for page_number, page_text in pages:

        page_chunks = chunk_text(
            text=page_text,
            chunk_size=1000,
            chunk_overlap=150,
            page_number=page_number,
        )

        for chunk in page_chunks:
            prepared_chunks.append(
                {
                    "chunk_index": global_chunk_index,
                    "content": chunk.content,
                    "page_number": chunk.page_number,
                }
            )

            global_chunk_index += 1

    if not prepared_chunks:
        raise ValueError("No readable text was found in the document.")

    # Step 2: Generate embeddings before modifying database records.
    records = []

    for chunk in prepared_chunks:
        embedding = generate_embedding(chunk["content"])

        records.append(
            DocumentChunk(
                document_id=document_id,
                chunk_index=chunk["chunk_index"],
                content=chunk["content"],
                embedding=embedding,
                page_number=chunk["page_number"],
            )
        )

    # Step 3: Replace existing chunks for this document.
    try:
        db.query(DocumentChunk).filter(
            DocumentChunk.document_id == document_id
        ).delete(synchronize_session=False)

        db.add_all(records)
        db.commit()

        return len(records)

    except Exception:
        db.rollback()
        raise
