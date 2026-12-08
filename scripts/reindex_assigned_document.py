from uuid import UUID

from sqlalchemy import select

from backend.app.db.session import SessionLocal
from backend.app.models.document_extraction import DocumentExtraction
from backend.app.modules.rag.ingestion import ingest_document_pages


DOCUMENT_ID = UUID("02bf5456-36ed-47fa-9481-07d6770565c3")


def main():
    db = SessionLocal()

    try:
        extractions = db.execute(
            select(DocumentExtraction)
            .where(DocumentExtraction.document_id == DOCUMENT_ID)
            .order_by(DocumentExtraction.page_number)
        ).scalars().all()

        if not extractions:
            print("No extracted text found. Nothing to index.")
            return

        pages = [
            (item.page_number, item.extracted_text)
            for item in extractions
            if item.extracted_text and item.extracted_text.strip()
        ]

        if not pages:
            print("Extracted pages contain no readable text.")
            return

        print(f"Found {len(pages)} extracted page(s).")
        print("Generating RAG chunks and embeddings...")

        chunk_count = ingest_document_pages(
            db=db,
            document_id=DOCUMENT_ID,
            pages=pages,
        )

        print(f"Successfully indexed document.")
        print(f"RAG chunks created: {chunk_count}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
