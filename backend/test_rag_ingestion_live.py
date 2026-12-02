from pathlib import Path

import pymupdf

from backend.app.db.session import SessionLocal
from backend.app.modules.rag.ingestion import ingest_document_pages


PDF_PATH = Path(
    r"C:\Users\shiva\Desktop\loan-document-review-assistant"
    r"\storage\uploads\8147f8ffe62c4c4aa1c861a79bbe5951.pdf"
)

DOCUMENT_ID = "7ac7af6f-e771-4a3e-8ee8-f26413e86333"


def main():
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"PDF not found: {PDF_PATH}")

    # Step 1: Extract text page by page.
    pages = []

    with pymupdf.open(PDF_PATH) as pdf:
        for page in pdf:
            page_number = page.number + 1
            page_text = page.get_text("text")

            if page_text.strip():
                pages.append((page_number, page_text))

    print("Pages containing text:", len(pages))

    if not pages:
        raise ValueError(
            "No selectable text found. OCR will be needed for this PDF."
        )

    print("Total extracted characters:", sum(len(text) for _, text in pages))

    # Step 2: Generate chunks, embeddings and save to PostgreSQL.
    db = SessionLocal()

    try:
        saved_count = ingest_document_pages(
            db=db,
            document_id=DOCUMENT_ID,
            pages=pages,
        )

        print("Chunks saved successfully:", saved_count)

    finally:
        db.close()


if __name__ == "__main__":
    main()
