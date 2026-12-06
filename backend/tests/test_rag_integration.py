from decimal import Decimal

import pytest

from backend.app.models import Applicant, Application, Document
from backend.app.models.document_chunk import DocumentChunk
from backend.app.modules.rag import ingestion, retrieval


def create_test_document(
    db_session,
    document_type="payslip",
    filename="test_payslip.pdf",
):
    applicant = Applicant(
        full_name="RAG Integration Applicant",
        phone_number="9999999999",
    )

    db_session.add(applicant)
    db_session.flush()

    application = Application(
        applicant_id=applicant.id,
        loan_type="Personal Loan",
        requested_amount=Decimal("250000.00"),
    )

    db_session.add(application)
    db_session.flush()

    document = Document(
        application_id=application.id,
        document_type=document_type,
        original_filename=filename,
        stored_filename=filename,
        storage_path=f"storage/uploads/{filename}",
        content_type="application/pdf",
        file_size_bytes=100,
        sha256="a" * 64 if document_type == "payslip" else "b" * 64,
        status="processed",
    )

    db_session.add(document)
    db_session.commit()

    return document


def make_embedding(index=0):
    embedding = [0.0] * 768
    embedding[index] = 1.0
    return embedding


def test_ingest_document_pages(
    db_session,
    monkeypatch,
):
    document = create_test_document(db_session)

    generated_texts = []

    def fake_generate_embedding(text):
        generated_texts.append(text)
        return make_embedding(0)

    monkeypatch.setattr(
        ingestion,
        "generate_document_embedding",
        fake_generate_embedding,
    )

    pages = [
        (
            1,
            "Employee Name: Aarav Mehta\n"
            "Gross Salary: INR 70000\n"
            "Net Salary: INR 58500",
        )
    ]

    result = ingestion.ingest_document_pages(
        db=db_session,
        document_id=document.id,
        pages=pages,
    )

    assert result == 1
    assert len(generated_texts) == 1

    chunks = (
        db_session.query(DocumentChunk)
        .filter(
            DocumentChunk.document_id == document.id
        )
        .all()
    )

    assert len(chunks) == 1
    assert chunks[0].page_number == 1
    assert chunks[0].chunk_index == 0
    assert "Aarav Mehta" in chunks[0].content
    assert len(chunks[0].embedding) == 768


def test_ingestion_replaces_existing_chunks(
    db_session,
    monkeypatch,
):
    document = create_test_document(db_session)

    old_chunk = DocumentChunk(
        document_id=document.id,
        chunk_index=0,
        content="Old document content",
        embedding=make_embedding(0),
        page_number=1,
    )

    db_session.add(old_chunk)
    db_session.commit()

    monkeypatch.setattr(
        ingestion,
        "generate_document_embedding",
        lambda text: make_embedding(1),
    )

    result = ingestion.ingest_document_pages(
        db=db_session,
        document_id=document.id,
        pages=[
            (1, "Updated payslip information for testing.")
        ],
    )

    assert result == 1

    chunks = (
        db_session.query(DocumentChunk)
        .filter(
            DocumentChunk.document_id == document.id
        )
        .all()
    )

    assert len(chunks) == 1
    assert chunks[0].content == "Updated payslip information for testing."


def test_ingestion_rejects_empty_pages(db_session):
    document = create_test_document(db_session)

    with pytest.raises(
        ValueError,
        match="No document pages were provided",
    ):
        ingestion.ingest_document_pages(
            db=db_session,
            document_id=document.id,
            pages=[],
        )


def test_ingestion_rejects_pages_without_readable_text(
    db_session,
):
    document = create_test_document(db_session)

    with pytest.raises(
        ValueError,
        match="No readable text",
    ):
        ingestion.ingest_document_pages(
            db=db_session,
            document_id=document.id,
            pages=[
                (1, ""),
                (2, "   "),
            ],
        )


def test_retrieve_relevant_chunks_by_similarity(
    db_session,
    monkeypatch,
):
    document = create_test_document(db_session)

    relevant_chunk = DocumentChunk(
        document_id=document.id,
        chunk_index=0,
        content="Net salary is INR 58500.",
        embedding=make_embedding(0),
        page_number=1,
    )

    unrelated_chunk = DocumentChunk(
        document_id=document.id,
        chunk_index=1,
        content="Employee address information.",
        embedding=make_embedding(1),
        page_number=2,
    )

    db_session.add_all([
        relevant_chunk,
        unrelated_chunk,
    ])
    db_session.commit()

    monkeypatch.setattr(
        retrieval,
        "generate_query_embedding",
        lambda question: make_embedding(0),
    )

    results = retrieval.retrieve_relevant_chunks(
        db=db_session,
        question="What is the net salary?",
        document_id=document.id,
        top_k=2,
    )

    assert len(results) == 2

    assert results[0]["content"] == "Net salary is INR 58500."
    assert results[0]["similarity_score"] == pytest.approx(1.0)

    assert results[1]["content"] == "Employee address information."
    assert results[1]["similarity_score"] == pytest.approx(0.0)

    assert results[0]["document_type"] == "payslip"
    assert results[0]["original_filename"] == "test_payslip.pdf"


def test_retrieval_filters_by_application(
    db_session,
    monkeypatch,
):
    payslip = create_test_document(
        db_session,
        document_type="payslip",
        filename="payslip.pdf",
    )

    bank_statement = create_test_document(
        db_session,
        document_type="bank_statement",
        filename="bank_statement.pdf",
    )

    db_session.add_all([
        DocumentChunk(
            document_id=payslip.id,
            chunk_index=0,
            content="Net salary INR 58500.",
            embedding=make_embedding(0),
            page_number=1,
        ),
        DocumentChunk(
            document_id=bank_statement.id,
            chunk_index=0,
            content="Closing balance INR 138450.",
            embedding=make_embedding(0),
            page_number=1,
        ),
    ])

    db_session.commit()

    monkeypatch.setattr(
        retrieval,
        "generate_query_embedding",
        lambda question: make_embedding(0),
    )

    results = retrieval.retrieve_relevant_chunks(
        db=db_session,
        question="Show financial information",
        application_id=payslip.application_id,
        document_types=["payslip"],
        top_k=5,
    )

    assert len(results) == 1
    assert results[0]["document_type"] == "payslip"
    assert results[0]["content"] == "Net salary INR 58500."


def test_retrieval_rejects_missing_scope(db_session):
    with pytest.raises(
        ValueError,
        match="document_id or application_id is required",
    ):
        retrieval.retrieve_relevant_chunks(
            db=db_session,
            question="What is the salary?",
        )


def test_retrieval_rejects_empty_question(db_session):
    with pytest.raises(
        ValueError,
        match="Question cannot be empty",
    ):
        retrieval.retrieve_relevant_chunks(
            db=db_session,
            question=" ",
            document_id=None,
            application_id=None,
        )

def test_retrieval_rejects_invalid_document_type(
    db_session,
):
    document = create_test_document(db_session)

    with pytest.raises(
        ValueError,
        match="Invalid document types",
    ):
        retrieval.retrieve_relevant_chunks(
            db=db_session,
            question="Find salary information",
            document_id=document.id,
            document_types=["invalid_type"],
        )