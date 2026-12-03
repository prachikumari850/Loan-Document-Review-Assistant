from uuid import UUID

from backend.app.db.session import SessionLocal
from backend.app.modules.documents.text_extractor import extract_document_text
from backend.app.modules.rag.ingestion import ingest_document_pages


PROJECT_ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]

documents = [
    {
        "name": "Identity",
        "id": UUID("7ac7af6f-e771-4a3e-8ee8-f26413e86333"),
        "path": PROJECT_ROOT / "storage/uploads/8147f8ffe62c4c4aa1c861a79bbe5951.pdf",
    },
    {
        "name": "Payslip",
        "id": UUID("511ccf34-07c0-4e8b-b594-687c4ba39a90"),
        "path": PROJECT_ROOT / "storage/uploads/0e4c31fbf22f420b8465eb2147a8e1b5.pdf",
    },
    {
        "name": "Bank statement",
        "id": UUID("8f163f2c-8e54-4b75-84e7-19a6d5b22a07"),
        "path": PROJECT_ROOT / "storage/uploads/35de3313126946a990e095593b5526e8.pdf",
    },
]

db = SessionLocal()

try:
    for document in documents:
        print(f"\nProcessing: {document['name']}")

        if not document["path"].exists():
            raise FileNotFoundError(document["path"])

        extracted = extract_document_text(str(document["path"]))

        pages = [
            (page["page_number"], page["text"])
            for page in extracted["pages"]
            if page["has_text"]
        ]

        count = ingest_document_pages(
            db=db,
            document_id=document["id"],
            pages=pages,
        )

        print(f"Chunks saved: {count}")

    print("\nAll three documents re-ingested successfully.")

finally:
    db.close()
