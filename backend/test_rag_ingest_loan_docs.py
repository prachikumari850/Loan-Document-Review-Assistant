from pathlib import Path
from uuid import UUID

import pymupdf

from backend.app.db.session import SessionLocal
from backend.app.modules.rag.ingestion import ingest_document_pages


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DOCUMENTS = [
    {
        "name": "Payslip",
        "document_id": UUID(
            "511ccf34-07c0-4e8b-b594-687c4ba39a90"
        ),
        "pdf_path": PROJECT_ROOT / "storage/uploads/0e4c31fbf22f420b8465eb2147a8e1b5.pdf",
    },
    {
        "name": "Bank Statement",
        "document_id": UUID(
            "8f163f2c-8e54-4b75-84e7-19a6d5b22a07"
        ),
        "pdf_path": PROJECT_ROOT / "storage/uploads/35de3313126946a990e095593b5526e8.pdf",
    },
]


def extract_pdf_pages(pdf_path: Path) -> list[tuple[int, str]]:
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    pages = []

    with pymupdf.open(pdf_path) as pdf:
        for page in pdf:
            page_number = page.number + 1
            page_text = page.get_text("text")

            if page_text.strip():
                pages.append((page_number, page_text))

    if not pages:
        raise ValueError(
            f"No selectable text found in {pdf_path.name}. "
            "OCR processing is required."
        )

    return pages


def main():
    db = SessionLocal()

    try:
        for document in DOCUMENTS:
            print(f"\nProcessing: {document['name']}")

            pages = extract_pdf_pages(document["pdf_path"])

            print("Pages containing text:", len(pages))
            print(
                "Extracted characters:",
                sum(len(text) for _, text in pages),
            )

            saved_count = ingest_document_pages(
                db=db,
                document_id=document["document_id"],
                pages=pages,
            )

            print("Chunks saved:", saved_count)

    finally:
        db.close()


if __name__ == "__main__":
    main()
