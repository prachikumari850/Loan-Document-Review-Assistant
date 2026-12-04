from sqlalchemy import select

from backend.app.db.session import SessionLocal
from backend.app.models.document import Document
from backend.app.models.document_extraction import DocumentExtraction
from backend.app.modules.rag.ingestion import ingest_document_pages


def reembed_all_documents():
    db = SessionLocal()

    try:
        documents = db.scalars(
            select(Document).order_by(Document.created_at)
        ).all()

        if not documents:
            print("No documents found.")
            return

        total_documents = len(documents)
        total_chunks = 0

        print(f"Found {total_documents} documents.")

        for index, document in enumerate(documents, start=1):
            print(
                f"\n[{index}/{total_documents}] "
                f"Processing: {document.original_filename}"
            )

            extractions = db.scalars(
                select(DocumentExtraction)
                .where(
                    DocumentExtraction.document_id == document.id
                )
                .order_by(DocumentExtraction.page_number)
            ).all()

            if not extractions:
                print("Skipped: No extracted page text found.")
                continue

            pages = [
                (item.page_number, item.extracted_text)
                for item in extractions
            ]

            chunk_count = ingest_document_pages(
                db=db,
                document_id=document.id,
                pages=pages,
            )

            total_chunks += chunk_count

            print(f"Updated {chunk_count} chunks.")

        print("\nRe-embedding completed.")
        print(f"Documents checked: {total_documents}")
        print(f"Chunks generated: {total_chunks}")

    except Exception as exc:
        db.rollback()
        print(f"\nRe-embedding failed: {exc}")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    reembed_all_documents()
