from uuid import uuid4
from unittest.mock import Mock, patch

import pytest

from backend.app.modules.rag.answer import (
    build_salary_matching_answer,
    generate_rag_answer,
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
