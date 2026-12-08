import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from backend.app.models.document_extraction import DocumentExtraction
from backend.app.models.document_structured_extraction import (
    DocumentStructuredExtraction,
)
from backend.app.modules.documents import processing_service
from backend.app.models.review_case import ReviewCase

class FakeQuery:
    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return None

    def delete(self, **kwargs):
        return 0

class FakeDB:
    def __init__(self, document):
        self.document = document
        self.added_objects = []
        self.committed = False

    def get(self, model, document_id):
        return self.document

    def query(self, model):
        return FakeQuery()

    def add(self, obj):
        self.added_objects.append(obj)

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        pass


@pytest.mark.parametrize(
    "net_salary, expected_status, expected_document_status",
    [
        ("49100", "passed", "processed"),
        ("50000", "failed", "review_required"),
        (None, "incomplete", "review_required"),
    ],
)
def test_process_document_salary_reconciliation(
    tmp_path,
    monkeypatch,
    net_salary,
    expected_status,
    expected_document_status,
):
    document_id = uuid4()
    application_id = uuid4()

    file_path = tmp_path / "test_payslip.pdf"
    file_path.write_bytes(b"fake pdf content")

    document = SimpleNamespace(
        id=document_id,
        application_id=application_id,
        document_type="payslip",
        original_filename="test_payslip.pdf",
        storage_path=str(file_path),
        status="uploaded",
    )

    db = FakeDB(document)

    rag_ingestion_calls = []

    def fake_ingest_document_pages(
        db,
        document_id,
        pages,
        commit=True,
    ):
        rag_ingestion_calls.append({
            "document_id": document_id,
            "pages": pages,
            "commit": commit,
        })
        return 1

    monkeypatch.setattr(
        processing_service,
        "ingest_document_pages",
        fake_ingest_document_pages,
    )

    monkeypatch.setattr(
        processing_service,
        "extract_document_text",
        lambda **kwargs: {
            "pages": [
                {
                    "page_number": 1,
                    "text": "Synthetic payslip text",
                    "extraction_method": "native",
                }
            ],
            "total_pages": 1,
            "pages_with_text": 1,
        },
    )

    monkeypatch.setattr(
        processing_service,
        "extract_payslip_fields",
        lambda text: SimpleNamespace(
            model_dump=lambda mode: {
                "employee_name": "Aarav Mehta",
                "gross_salary": "58500",
                "total_deductions": "9400",
                "net_salary": net_salary,
            }
        ),
    )

    result = processing_service.process_document(
        db=db,
        document_id=document_id,
    )

    assert db.committed is True

    assert len(rag_ingestion_calls) == 1

    assert rag_ingestion_calls[0]["document_id"] == document_id

    assert rag_ingestion_calls[0]["pages"] == [
        (1, "Synthetic payslip text")
    ]

    assert rag_ingestion_calls[0]["commit"] is False

    assert result["rag_chunks_created"] == 1

    assert result["status"] == expected_document_status

    assert result["structured_extraction_status"] == (
        "completed" if expected_status == "passed" else "review_required"
    )

    reconciliation = result["structured_data"]["salary_reconciliation"]

    assert reconciliation["status"] == expected_status
    assert reconciliation["expected_net_salary"] == "49100"

    assert document.status == expected_document_status

    saved_page = next(
        obj
        for obj in db.added_objects
        if isinstance(obj, DocumentExtraction)
    )

    assert saved_page.extracted_text == "Synthetic payslip text"

    saved_structured = next(
        obj
        for obj in db.added_objects
        if isinstance(obj, DocumentStructuredExtraction)
    )

    saved_data = json.loads(saved_structured.extracted_data)

    assert saved_data["salary_reconciliation"]["status"] == expected_status
    assert saved_structured.extraction_status == (
        "completed" if expected_status == "passed" else "review_required"
    )

    review_cases = [
        obj
        for obj in db.added_objects
        if isinstance(obj, ReviewCase)
    ]

    if expected_document_status == "review_required":
        assert len(review_cases) == 1
        assert review_cases[0].document_id == document_id
        assert review_cases[0].review_status == "pending"
    else:
        assert len(review_cases) == 0 