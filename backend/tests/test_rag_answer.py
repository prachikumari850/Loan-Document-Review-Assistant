from uuid import uuid4
from unittest.mock import Mock, patch
from types import SimpleNamespace

import pytest
import json
import httpx

from backend.app.modules.rag.answer import (
    build_salary_matching_answer,
    generate_rag_answer,
    get_verification_for_sources,
    get_retrieval_document_types,
)


def test_generate_rag_answer_returns_answer_and_sources():
    document_id = uuid4()
    chunk_id = uuid4()

    fake_chunk = {
        "document_id": document_id,
        "document_type": "IDENTITY_PROFILE",
        "original_filename": "synthetic_identity_profile.pdf",
        "chunk_id": chunk_id,
        "chunk_index": 0,
        "page_number": 1,
        "content": "Applicant date of birth is 14 August 1996.",
        "similarity_score": 0.85,
    }

    fake_response = Mock()
    fake_response.json.return_value = {
        "response": "The applicant's date of birth is 14 August 1996."
    }
    fake_response.raise_for_status.return_value = None

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.httpx.post",
            return_value=fake_response,
        ),
    ):
        result = generate_rag_answer(
            db=Mock(),
            question="What is the applicant's date of birth?",
            document_id=document_id,
        )

    assert result["answer"] == (
        "The applicant's date of birth is 14 August 1996."
    )

    assert len(result["sources"]) == 1

    source = result["sources"][0]

    assert source["document_id"] == str(document_id)
    assert source["document_type"] == "IDENTITY_PROFILE"
    assert source["file_name"] == "synthetic_identity_profile.pdf"
    assert source["chunk_id"] == str(chunk_id)
    assert source["chunk_index"] == 0
    assert source["page_number"] == 1
    assert source["evidence_text"] == (
        "Applicant date of birth is 14 August 1996."
    )
    assert source["similarity_score"] == 0.85


def test_no_relevant_chunks_returns_no_information():
    with patch(
        "backend.app.modules.rag.answer.retrieve_relevant_chunks",
        return_value=[],
    ):
        result = generate_rag_answer(
            db=Mock(),
            question="What is the applicant's date of birth?",
            document_id=uuid4(),
        )

    assert result["answer"] == (
        "I could not find relevant information in the available documents."
    )
    assert result["sources"] == []


def test_empty_question_raises_error():
    with pytest.raises(ValueError, match="Question cannot be empty"):
        generate_rag_answer(
            db=Mock(),
            question=" ",
            document_id=uuid4(),
        )


def test_salary_matching_answer_shows_monthly_matches():
    payslip = {
        "net_salary": 58500.00,
    }

    bank_matching = {
        "status": "passed",
        "matched_transactions": [
            {
                "date": "2026-01-30",
                "amount": 58500.00,
                "description": "Salary credit - NORTHSTAR ANALYTICS",
            },
            {
                "date": "2026-02-27",
                "amount": 58500.00,
                "description": "Salary credit - NORTHSTAR ANALYTICS",
            },
            {
                "date": "2026-03-31",
                "amount": 58500.00,
                "description": "Salary credit - NORTHSTAR ANALYTICS",
            },
        ],
        "missing_months": [],
        "mismatched_transactions": [],
    }

    answer = build_salary_matching_answer(
        payslip,
        bank_matching,
    )

    assert "Expected monthly net salary: INR 58500.0" in answer
    assert "Overall status: PASSED" in answer

    assert "January 2026" in answer
    assert "February 2026" in answer
    assert "March 2026" in answer

    assert answer.count("- Status: MATCH") == 3


def test_salary_matching_answer_reports_missing_month():
    payslip = {
        "net_salary": 58500.00,
    }

    bank_matching = {
        "status": "review_required",
        "matched_transactions": [
            {
                "date": "2026-01-30",
                "amount": 58500.00,
                "description": "Salary credit - NORTHSTAR ANALYTICS",
            },
            {
                "date": "2026-03-31",
                "amount": 58500.00,
                "description": "Salary credit - NORTHSTAR ANALYTICS",
            },
        ],
        "missing_months": ["February 2026"],
        "mismatched_transactions": [],
    }

    answer = build_salary_matching_answer(
        payslip,
        bank_matching,
    )

    assert "Overall status: REVIEW_REQUIRED" in answer
    assert "February 2026: MISSING" in answer
    assert answer.count("- Status: MATCH") == 2


def test_salary_matching_answer_reports_incorrect_amount():
    payslip = {
        "net_salary": 58500.00,
    }

    bank_matching = {
        "status": "failed",
        "matched_transactions": [
            {
                "date": "2026-01-30",
                "amount": 58500.00,
                "description": "Salary credit - NORTHSTAR ANALYTICS",
            },
        ],
        "missing_months": [],
        "mismatched_transactions": [
            {
                "date": "2026-02-27",
                "expected_amount": 58500.00,
                "actual_amount": 55000.00,
            },
        ],
    }

    answer = build_salary_matching_answer(
        payslip,
        bank_matching,
    )

    assert "Overall status: FAILED" in answer
    assert "Date: 2026-02-27" in answer
    assert "Expected: INR 58500.0" in answer
    assert "Received: INR 55000.0" in answer
    assert "- Status: MISMATCH" in answer


def test_salary_matching_answer_handles_missing_net_salary():
    payslip = {
        "net_salary": None,
    }

    bank_matching = {
        "status": "review_required",
        "matched_transactions": [],
        "missing_months": [],
        "mismatched_transactions": [],
    }

    answer = build_salary_matching_answer(
        payslip,
        bank_matching,
    )

    assert "Expected monthly net salary: INR Not available" in answer
    assert "Overall status: REVIEW_REQUIRED" in answer


def test_salary_answer_does_not_show_bank_status_without_bank_source():
    payslip_id = uuid4()
    bank_id = uuid4()

    verification = SimpleNamespace(
        id=uuid4(),
        overall_status="passed",
        payslip_document_id=payslip_id,
        bank_statement_document_id=bank_id,
        result_data={
            "extracted_data": {
                "payslip": {
                    "gross_salary": "70000.00",
                    "total_deductions": "11500.00",
                    "net_salary": "58500.00",
                }
            },
            "verification": {
                "bank_salary_matching": {
                    "status": "passed"
                }
            },
        },
    )

    fake_chunk = {
        "document_id": payslip_id,
        "document_type": "payslip",
        "original_filename": "payslip.pdf",
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "content": "Gross salary 70000.00 Net salary 58500.00",
        "similarity_score": 0.85,
    }

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.get_verification_for_sources",
            return_value=verification,
        ),
    ):
        result = generate_rag_answer(
            db=Mock(),
            question="What is the applicant's monthly salary?",
            application_id=uuid4(),
        )

    assert "Gross salary: INR 70000.00" in result["answer"]
    assert "Net salary: INR 58500.00" in result["answer"]
    assert "Bank salary matching status" not in result["answer"]
    assert result["verification_id"] == str(verification.id)


def test_salary_reconciliation_does_not_use_verification_without_bank_source():
    payslip_id = uuid4()

    fake_chunk = {
        "document_id": payslip_id,
        "document_type": "payslip",
        "original_filename": "payslip.pdf",
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "content": "Net salary is INR 58500.00",
        "similarity_score": 0.85,
    }

    fake_response = Mock()
    fake_response.json.return_value = {
        "response": "The retrieved payslip shows a net salary of INR 58,500."
    }
    fake_response.raise_for_status.return_value = None

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.get_verification_for_sources",
            return_value=None,
        ) as verification_lookup,
        patch(
            "backend.app.modules.rag.answer.httpx.post",
            return_value=fake_response,
        ),
    ):
        result = generate_rag_answer(
            db=Mock(),
            question="Does the monthly salary match the bank credits?",
            application_id=uuid4(),
        )

    assert result["answer"] == (
        "The retrieved payslip shows a net salary of INR 58,500."
    )
    assert "verification_id" not in result

    lookup_args = verification_lookup.call_args.kwargs

    assert lookup_args["source_document_ids"] == {payslip_id}
    assert lookup_args["question"] == (
        "Does the monthly salary match the bank credits?"
    )


def test_bank_answer_works_without_payslip_source():
    bank_id = uuid4()

    verification = SimpleNamespace(
        id=uuid4(),
        overall_status="passed",
        payslip_document_id=uuid4(),
        bank_statement_document_id=bank_id,
        result_data={
            "extracted_data": {
                "bank_statement": {
                    "statement_start_date": "2026-01-01",
                    "statement_end_date": "2026-03-31",
                    "opening_balance": "15000.00",
                    "closing_balance": "138450.00",
                }
            },
            "verification": {},
        },
    )

    fake_chunk = {
        "document_id": bank_id,
        "document_type": "bank_statement",
        "original_filename": "bank_statement.pdf",
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "content": "Closing balance INR 138450.00",
        "similarity_score": 0.85,
    }

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.get_verification_for_sources",
            return_value=verification,
        ),
    ):
        result = generate_rag_answer(
            db=Mock(),
            question="What is the bank statement closing balance?",
            application_id=uuid4(),
        )

    assert "Closing balance: INR 138450.00" in result["answer"]
    assert result["verification_id"] == str(verification.id)


def test_salary_reconciliation_lookup_requires_both_document_ids():
    payslip_id = uuid4()
    bank_id = uuid4()
    application_id = uuid4()

    fake_query = Mock()
    fake_query.filter.return_value = fake_query
    fake_query.order_by.return_value = fake_query
    fake_query.first.return_value = None

    db = Mock()
    db.query.return_value = fake_query

    result = get_verification_for_sources(
        db=db,
        application_id=application_id,
        question="Does the monthly salary match the bank credits?",
        source_document_ids={payslip_id},
    )

    assert result is None

    assert fake_query.filter.call_count == 2

    filter_expressions = [
        str(expression)
        for call in fake_query.filter.call_args_list
        for expression in call.args
    ]

    assert any(
        "application_id" in expression
        for expression in filter_expressions
    )

    assert any(
        "payslip_document_id" in expression
        for expression in filter_expressions
    )

    assert any(
        "bank_statement_document_id" in expression
        for expression in filter_expressions
    )


@pytest.mark.parametrize(
    "question, expected_types",
    [
        (
            "Does the monthly salary match the bank credits?",
            ["payslip", "bank_statement"],
        ),
        (
            "What is the bank statement closing balance?",
            ["bank_statement"],
        ),
        (
            "What is the applicant's monthly salary?",
            ["payslip"],
        ),
        (
            "What is the applicant's date of birth?",
            ["identity_profile", "pan", "aadhaar", "payslip"],
        ),
        (
            "What is the applicant's full name?",
            ["identity_profile", "pan", "aadhaar", "payslip"],
        ),
        (
            "What is the applicant's PAN?",
            ["identity_profile", "pan", "aadhaar", "payslip"],
        ),
        (
            "What is the Aadhaar number?",
            ["identity_profile", "pan", "aadhaar", "payslip"],
        ),
        (
            "Summarize all available documents.",
            None,
        ),
        (
            "What information is available in this application?",
            None,
        ),
    ],
)
def test_retrieval_document_types(
    question,
    expected_types,
):
    assert get_retrieval_document_types(question) == expected_types


def test_salary_matching_takes_priority_over_salary():
    question = "Does the monthly salary match the bank credits?"

    assert get_retrieval_document_types(question) == [
        "payslip",
        "bank_statement",
    ]


def test_general_question_does_not_apply_document_filter():
    question = "Summarize the available application information."

    assert get_retrieval_document_types(question) is None


def test_ollama_connection_error():
    document_id = uuid4()

    fake_chunk = {
        "document_id": document_id,
        "document_type": "payslip",
        "original_filename": "payslip.pdf",
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "content": "Net salary is INR 58500.",
        "similarity_score": 0.85,
    }

    request = httpx.Request(
        "POST",
        "http://localhost:11434/api/generate",
    )

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.httpx.post",
            side_effect=httpx.ConnectError(
                "Connection failed",
                request=request,
            ),
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Cannot connect to Ollama",
        ):
            generate_rag_answer(
                db=Mock(),
                question="Summarize this payslip.",
                document_id=document_id,
            )


def test_ollama_timeout_error():
    document_id = uuid4()

    fake_chunk = {
        "document_id": document_id,
        "document_type": "payslip",
        "original_filename": "payslip.pdf",
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "content": "Net salary is INR 58500.",
        "similarity_score": 0.85,
    }

    request = httpx.Request(
        "POST",
        "http://localhost:11434/api/generate",
    )

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.httpx.post",
            side_effect=httpx.ReadTimeout(
                "Request timed out",
                request=request,
            ),
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Ollama answer generation timed out",
        ):
            generate_rag_answer(
                db=Mock(),
                question="Summarize this payslip.",
                document_id=document_id,
            )


def test_ollama_http_error():
    document_id = uuid4()

    fake_chunk = {
        "document_id": document_id,
        "document_type": "payslip",
        "original_filename": "payslip.pdf",
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "content": "Net salary is INR 58500.",
        "similarity_score": 0.85,
    }

    request = httpx.Request(
        "POST",
        "http://localhost:11434/api/generate",
    )

    response = httpx.Response(
        500,
        request=request,
    )

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.httpx.post",
            side_effect=httpx.HTTPStatusError(
                "Server error",
                request=request,
                response=response,
            ),
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Ollama returned HTTP error: 500",
        ):
            generate_rag_answer(
                db=Mock(),
                question="Summarize this payslip.",
                document_id=document_id,
            )


def test_ollama_invalid_json_response():
    document_id = uuid4()

    fake_chunk = {
        "document_id": document_id,
        "document_type": "payslip",
        "original_filename": "payslip.pdf",
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "content": "Net salary is INR 58500.",
        "similarity_score": 0.85,
    }

    fake_response = Mock()

    fake_response.raise_for_status.return_value = None

    fake_response.json.side_effect = json.JSONDecodeError(
        "Invalid JSON",
        "",
        0,
    )

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.httpx.post",
            return_value=fake_response,
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Ollama returned an invalid JSON response",
        ):
            generate_rag_answer(
                db=Mock(),
                question="Summarize this payslip.",
                document_id=document_id,
            )


def test_ollama_empty_answer_raises_value_error():
    document_id = uuid4()

    fake_chunk = {
        "document_id": document_id,
        "document_type": "payslip",
        "original_filename": "payslip.pdf",
        "chunk_id": uuid4(),
        "chunk_index": 0,
        "page_number": 1,
        "content": "Net salary is INR 58500.",
        "similarity_score": 0.85,
    }

    fake_response = Mock()

    fake_response.raise_for_status.return_value = None

    fake_response.json.return_value = {
        "response": "   "
    }

    with (
        patch(
            "backend.app.modules.rag.answer.retrieve_relevant_chunks",
            return_value=[fake_chunk],
        ),
        patch(
            "backend.app.modules.rag.answer.httpx.post",
            return_value=fake_response,
        ),
    ):
        with pytest.raises(
            ValueError,
            match="Ollama returned an empty answer",
        ):
            generate_rag_answer(
                db=Mock(),
                question="Summarize this payslip.",
                document_id=document_id,
            )
