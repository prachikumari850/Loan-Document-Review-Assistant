from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.document_chunk import DocumentChunk
from backend.app.modules.rag.chunking import chunk_text
from backend.app.modules.rag.text_cleaner import clean_rag_text
from backend.app.integrations.embeddings import generate_document_embedding


def ingest_document_pages(
    db: Session,
    document_id: UUID,
    pages: list[tuple[int, str]],
    commit: bool = True,
) -> int:
    """
    Clean document pages, split them into chunks, generate embeddings,
    and save the chunks in PostgreSQL.
    """

    prepared_chunks = []
    global_chunk_index = 0

    # Step 1: Clean and split every page.
    for page_number, page_text in pages:

        cleaned_text = clean_rag_text(page_text)

        page_chunks = chunk_text(
            text=cleaned_text,
            chunk_size=1000,
            chunk_overlap=300,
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
        try:
            db.query(DocumentChunk).filter(
                DocumentChunk.document_id == document_id
            ).delete(synchronize_session=False)

            if commit:
                db.commit()
            else:
                db.flush()

            return 0

        except Exception:
            if commit:
                db.rollback()
            raise

    # Step 2: Generate embeddings before modifying database records.
    records = []

    for chunk in prepared_chunks:
        embedding = generate_document_embedding(chunk["content"])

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

        if commit:
            db.commit()
        else:
            db.flush()

        return len(records)

    except Exception:
        if commit:
            db.rollback()
        raise
