from decimal import Decimal

import pytest

from backend.app.models import Applicant, Application, Document
from backend.app.models.document_chunk import DocumentChunk
from backend.app.modules.rag import ingestion, retrieval
from backend.app.models.review_case import ReviewCase
from backend.app.models.user import User
from backend.app.models.verification_result import VerificationResult
from backend.app.modules.rag.answer import (
    build_document_salary_reconciliation_answer,
)
from backend.app.modules.rag.answer import (
    build_application_salary_reconciliation_answer,
)
from types import SimpleNamespace
from uuid import UUID

from backend.app.modules.rag import answer as rag_answer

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

def test_ingestion_handles_empty_pages(db_session):
    document = create_test_document(db_session)

    result = ingestion.ingest_document_pages(
        db=db_session,
        document_id=document.id,
        pages=[],
    )

    assert result == 0

    chunks = (
        db_session.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document.id)
        .all()
    )

    assert chunks == []

def test_ingestion_handles_pages_without_readable_text(db_session):
    document = create_test_document(db_session)

    result = ingestion.ingest_document_pages(
        db=db_session,
        document_id=document.id,
        pages=[
            (1, ""),
            (2, "   "),
        ],
    )

    assert result == 0

    chunks = (
        db_session.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document.id)
        .all()
    )

    assert chunks == []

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

def test_reviewer_retrieval_only_returns_assigned_documents(
    db_session,
    monkeypatch,
):
    # Create the first document and its application.
    document_a = create_test_document(
        db_session,
        document_type="payslip",
        filename="reviewer_a_payslip.pdf",
    )

    # Create a second document belonging to the SAME application.
    document_b = Document(
        application_id=document_a.application_id,
        document_type="bank_statement",
        original_filename="reviewer_b_bank_statement.pdf",
        stored_filename="reviewer_b_bank_statement.pdf",
        storage_path="storage/uploads/reviewer_b_bank_statement.pdf",
        content_type="application/pdf",
        file_size_bytes=100,
        sha256="c" * 64,
        status="processed",
    )

    db_session.add(document_b)

    # Create two separate Reviewers.
    reviewer_a = User(
        email="reviewer_a_rag@example.com",
        full_name="Reviewer A",
        password_hash="test_hash",
        role="reviewer",
        is_active=True,
    )

    reviewer_b = User(
        email="reviewer_b_rag@example.com",
        full_name="Reviewer B",
        password_hash="test_hash",
        role="reviewer",
        is_active=True,
    )

    db_session.add_all([reviewer_a, reviewer_b])
    db_session.flush()

    # Assign each Reviewer a different document.
    review_a = ReviewCase(
        document_id=document_a.id,
        assigned_reviewer_id=reviewer_a.id,
        assigned_reviewer=reviewer_a.full_name,
        review_status="pending",
    )

    review_b = ReviewCase(
        document_id=document_b.id,
        assigned_reviewer_id=reviewer_b.id,
        assigned_reviewer=reviewer_b.full_name,
        review_status="pending",
    )

    db_session.add_all([review_a, review_b])

    # Add chunks for both documents.
    chunk_a = DocumentChunk(
        document_id=document_a.id,
        chunk_index=0,
        content="Reviewer A document: Net salary INR 58500.",
        embedding=make_embedding(0),
        page_number=1,
    )

    chunk_b = DocumentChunk(
        document_id=document_b.id,
        chunk_index=0,
        content="Reviewer B document: Bank balance INR 138450.",
        embedding=make_embedding(0),
        page_number=1,
    )

    db_session.add_all([chunk_a, chunk_b])
    db_session.commit()

    # Avoid calling Ollama during the test.
    monkeypatch.setattr(
        retrieval,
        "generate_query_embedding",
        lambda question: make_embedding(0),
    )

    # Retrieve all relevant chunks as Reviewer A.
    results = retrieval.retrieve_relevant_chunks(
        db=db_session,
        question="Show the applicant's financial information.",
        application_id=document_a.application_id,
        top_k=5,
        current_user=reviewer_a,
    )

    # Reviewer A must only receive their assigned document.
    assert len(results) == 1

    assert results[0]["document_type"] == "payslip"

    assert (
        results[0]["content"]
        == "Reviewer A document: Net salary INR 58500."
    )

    # Reviewer B's document must never appear.
    returned_contents = [
        result["content"] for result in results
    ]

    assert (
        "Reviewer B document: Bank balance INR 138450."
        not in returned_contents
    )

def test_reviewer_can_retrieve_documents_linked_to_assigned_verification(
    db_session,
    monkeypatch,
):
    # Create an application and its payslip.
    payslip = create_test_document(
        db_session,
        document_type="payslip",
        filename="verification_payslip.pdf",
    )

    # Create two additional documents in the same application.
    bank_statement = Document(
        application_id=payslip.application_id,
        document_type="bank_statement",
        original_filename="verification_bank.pdf",
        stored_filename="verification_bank.pdf",
        storage_path="storage/uploads/verification_bank.pdf",
        content_type="application/pdf",
        file_size_bytes=100,
        sha256="d" * 64,
        status="processed",
    )

    identity = Document(
        application_id=payslip.application_id,
        document_type="identity",
        original_filename="verification_identity.pdf",
        stored_filename="verification_identity.pdf",
        storage_path="storage/uploads/verification_identity.pdf",
        content_type="application/pdf",
        file_size_bytes=100,
        sha256="e" * 64,
        status="processed",
    )

    db_session.add_all([bank_statement, identity])

    db_session.flush()

    # Create a verification result linking all three documents.
    verification = VerificationResult(
        application_id=payslip.application_id,
        payslip_document_id=payslip.id,
        bank_statement_document_id=bank_statement.id,
        identity_document_id=identity.id,
        overall_status="passed",
        result_data={},
    )

    reviewer = User(
        email="verification_reviewer@example.com",
        full_name="Verification Reviewer",
        password_hash="test_hash",
        role="reviewer",
        is_active=True,
    )

    db_session.add_all([verification, reviewer])
    db_session.flush()

    # Assign the verification result to this Reviewer.
    review_case = ReviewCase(
        verification_result_id=verification.id,
        assigned_reviewer_id=reviewer.id,
        assigned_reviewer=reviewer.full_name,
        review_status="pending",
    )

    db_session.add(review_case)

    # Add one chunk to each linked document.
    expected_documents = [
        (payslip, "Payslip salary INR 58500.", 0),
        (bank_statement, "Bank closing balance INR 138450.", 1),
        (identity, "Identity name Aarav Mehta.", 2),
    ]

    for document, content, index in expected_documents:
        db_session.add(
            DocumentChunk(
                document_id=document.id,
                chunk_index=0,
                content=content,
                embedding=make_embedding(0),
                page_number=1,
            )
        )

    db_session.commit()

    monkeypatch.setattr(
        retrieval,
        "generate_query_embedding",
        lambda question: make_embedding(0),
    )

    results = retrieval.retrieve_relevant_chunks(
        db=db_session,
        question="Show all applicant information.",
        application_id=payslip.application_id,
        top_k=10,
        current_user=reviewer,
    )

    returned_document_ids = {
        result["document_id"] for result in results
    }

    expected_document_ids = {
        payslip.id,
        bank_statement.id,
        identity.id,
    }

    assert returned_document_ids == expected_document_ids
    assert len(results) == 3


def test_document_salary_reconciliation_detects_mismatch():
    retrieved_chunks = [
        {
            "content": (
                "SALARY SLIP\n"
                "Gross earnings: INR 70,000.00\n"
                "Total deductions: INR 11,500.00\n"
                "Net salary payable: INR 60,000.00"
            )
        }
    ]

    answer = build_document_salary_reconciliation_answer(
        retrieved_chunks
    )

    assert answer is not None
    assert "Calculated net salary: INR 58,500.00" in answer
    assert "Difference: INR 1,500.00" in answer
    assert "Reconciliation status: MISMATCH." in answer


def test_document_salary_reconciliation_passes_matching_values():
    retrieved_chunks = [
        {
            "content": (
                "SALARY SLIP\n"
                "Gross earnings: INR 70,000.00\n"
                "Total deductions: INR 11,500.00\n"
                "Net salary payable: INR 58,500.00"
            )
        }
    ]

    answer = build_document_salary_reconciliation_answer(
        retrieved_chunks
    )

    assert answer is not None
    assert "Calculated net salary: INR 58,500.00" in answer
    assert "Difference: INR 0.00" in answer
    assert "Reconciliation status: PASSED." in answer


def test_document_salary_reconciliation_returns_none_when_value_missing():
    retrieved_chunks = [
        {
            "content": (
                "Gross earnings: INR 70,000.00\n"
                "Total deductions: INR 11,500.00"
            )
        }
    ]

    answer = build_document_salary_reconciliation_answer(
        retrieved_chunks
    )

    assert answer is None

def test_application_salary_reconciliation_checks_each_payslip_separately():
    retrieved_chunks = [
        {
            "document_id": "doc1",
            "document_type": "payslip",
            "original_filename": "payslip_1.pdf",
            "content": (
                "Gross earnings: INR 70,000.00\n"
                "Total deductions: INR 11,500.00\n"
                "Net salary payable: INR 60,000.00"
            ),
        },
        {
            "document_id": "doc2",
            "document_type": "payslip",
            "original_filename": "payslip_2.pdf",
            "content": (
                "Gross earnings: INR 50,000.00\n"
                "Total deductions: INR 5,000.00\n"
                "Net salary payable: INR 45,000.00"
            ),
        },
    ]

    answer = build_application_salary_reconciliation_answer(
        retrieved_chunks
    )

    assert answer is not None
    assert "payslip_1.pdf" in answer
    assert "payslip_2.pdf" in answer
    assert "Reconciliation status: MISMATCH." in answer
    assert "Reconciliation status: PASSED." in answer


def test_application_salary_reconciliation_marks_missing_values_incomplete():
    retrieved_chunks = [
        {
            "document_id": "doc1",
            "document_type": "payslip",
            "original_filename": "incomplete_payslip.pdf",
            "content": (
                "Gross earnings: INR 70,000.00\n"
                "Total deductions: INR 11,500.00"
            ),
        }
    ]

    answer = build_application_salary_reconciliation_answer(
        retrieved_chunks
    )

    assert answer is not None
    assert "incomplete_payslip.pdf" in answer
    assert "Reconciliation status: INCOMPLETE." in answer


def test_application_salary_reconciliation_returns_none_without_payslips():
    retrieved_chunks = [
        {
            "document_id": "doc3",
            "document_type": "bank_statement",
            "original_filename": "bank_statement.pdf",
            "content": "Salary credited: INR 58,500.00",
        }
    ]

    answer = build_application_salary_reconciliation_answer(
        retrieved_chunks
    )

    assert answer is None


def test_application_salary_reconciliation_ignores_bank_statements():
    retrieved_chunks = [
        {
            "document_id": "doc1",
            "document_type": "payslip",
            "original_filename": "payslip.pdf",
            "content": (
                "Gross earnings: INR 70,000.00\n"
                "Total deductions: INR 11,500.00\n"
                "Net salary payable: INR 58,500.00"
            ),
        },
        {
            "document_id": "doc2",
            "document_type": "bank_statement",
            "original_filename": "bank_statement.pdf",
            "content": "Salary credited: INR 58,500.00",
        },
    ]

    answer = build_application_salary_reconciliation_answer(
        retrieved_chunks
    )

    assert answer is not None
    assert "payslip.pdf" in answer
    assert "bank_statement.pdf" not in answer


def test_generate_rag_answer_reconciles_each_application_payslip(
    monkeypatch,
):
    retrieved_chunks = [
        {
            "document_id": "doc1",
            "document_type": "payslip",
            "original_filename": "payslip_1.pdf",
            "chunk_id": "chunk1",
            "chunk_index": 0,
            "page_number": 1,
            "content": (
                "Gross earnings: INR 70,000.00\n"
                "Total deductions: INR 11,500.00\n"
                "Net salary payable: INR 60,000.00"
            ),
            "similarity_score": 0.95,
        },
        {
            "document_id": "doc2",
            "document_type": "payslip",
            "original_filename": "payslip_2.pdf",
            "chunk_id": "chunk2",
            "chunk_index": 0,
            "page_number": 1,
            "content": (
                "Gross earnings: INR 50,000.00\n"
                "Total deductions: INR 5,000.00\n"
                "Net salary payable: INR 45,000.00"
            ),
            "similarity_score": 0.90,
        },
    ]

    monkeypatch.setattr(
        rag_answer,
        "retrieve_relevant_chunks",
        lambda **kwargs: retrieved_chunks,
    )

    def unexpected_verification_call(**kwargs):
        raise AssertionError(
            "Payslip arithmetic should return before structured verification."
        )

    monkeypatch.setattr(
        rag_answer,
        "get_verification_for_sources",
        unexpected_verification_call,
    )

    result = rag_answer.generate_rag_answer(
        db=None,
        question=(
            "Please reconcile gross salary, deductions, "
            "and net salary for this application."
        ),
        application_id=UUID(
            "0c1b41dc-6d5f-4008-8548-dc4a48b677a6"
        ),
    )

    assert "payslip_1.pdf" in result["answer"]
    assert "payslip_2.pdf" in result["answer"]
    assert "Reconciliation status: MISMATCH." in result["answer"]
    assert "Reconciliation status: PASSED." in result["answer"]
    assert len(result["sources"]) == 2


def test_generate_rag_answer_uses_bank_verification_for_salary_credits(
    monkeypatch,
):
    payslip_id = UUID("11111111-1111-1111-1111-111111111111")
    bank_id = UUID("22222222-2222-2222-2222-222222222222")

    retrieved_chunks = [
        {
            "document_id": payslip_id,
            "document_type": "payslip",
            "original_filename": "payslip.pdf",
            "chunk_id": UUID("33333333-3333-3333-3333-333333333333"),
            "chunk_index": 0,
            "page_number": 1,
            "content": (
                "Gross earnings: INR 70,000.00\n"
                "Total deductions: INR 11,500.00\n"
                "Net salary payable: INR 58,500.00"
            ),
            "similarity_score": 0.95,
        },
        {
            "document_id": bank_id,
            "document_type": "bank_statement",
            "original_filename": "bank_statement.pdf",
            "chunk_id": UUID("44444444-4444-4444-4444-444444444444"),
            "chunk_index": 0,
            "page_number": 1,
            "content": "Salary credited: INR 58,500.00",
            "similarity_score": 0.90,
        },
    ]

    verification_record = SimpleNamespace(
        id=UUID("55555555-5555-5555-5555-555555555555"),
        result_data={"verification": {}},
        overall_status="passed",
        bank_statement_document_id=bank_id,
    )

    monkeypatch.setattr(
        rag_answer,
        "retrieve_relevant_chunks",
        lambda **kwargs: retrieved_chunks,
    )

    def unexpected_payslip_reconciliation(chunks):
        raise AssertionError(
            "Bank-credit questions must not use payslip-only reconciliation."
        )

    monkeypatch.setattr(
        rag_answer,
        "build_application_salary_reconciliation_answer",
        unexpected_payslip_reconciliation,
    )

    def fake_get_verification(**kwargs):
        assert payslip_id in kwargs["source_document_ids"]
        assert bank_id in kwargs["source_document_ids"]
        return verification_record

    monkeypatch.setattr(
        rag_answer,
        "get_verification_for_sources",
        fake_get_verification,
    )

    monkeypatch.setattr(
        rag_answer,
        "build_financial_answer",
        lambda **kwargs: "BANK_VERIFICATION_PATH_USED",
    )

    result = rag_answer.generate_rag_answer(
        db=None,
        question="Does my salary match the amount credited in my bank?",
        application_id=UUID(
            "0c1b41dc-6d5f-4008-8548-dc4a48b677a6"
        ),
    )

    assert result["answer"] == "BANK_VERIFICATION_PATH_USED"
    assert result["verification_id"] == str(verification_record.id)
    assert result["verification_status"] == "passed"
