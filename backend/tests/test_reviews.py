from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from backend.app.api.v1.routes import reviews as reviews_route
from backend.app.models.review_case import ReviewCase

from backend.app.api.v1.routes.reviews import (
    ReviewerAssignmentRequest,
    ReviewStatusUpdateRequest,
    ReviewDecisionRequest,
)
from sqlalchemy.exc import SQLAlchemyError

def create_fake_db(review_cases):
    db = Mock()

    query = db.query.return_value

    query.filter.return_value.order_by.return_value.all.return_value = (
        review_cases
    )

    query.order_by.return_value.all.return_value = review_cases

    return db


def create_salary_review():
    verification_id = uuid4()
    application_id = uuid4()

    review = SimpleNamespace(
        id=uuid4(),
        verification_result_id=verification_id,
        document_id=None,
        assigned_reviewer="Prachi Jha",
        review_status="pending",
        decision=None,
        reviewer_comments=None,
        created_at=None,
        updated_at=None,
    )

    verification = SimpleNamespace(
        id=verification_id,
        application_id=application_id,
        overall_status="review_required",
    )

    return review, verification


def create_document_review():
    document_id = uuid4()

    review = SimpleNamespace(
        id=uuid4(),
        verification_result_id=None,
        document_id=document_id,
        assigned_reviewer=None,
        review_status="pending",
        decision=None,
        reviewer_comments="Document extraction requires manual review.",
        created_at=None,
        updated_at=None,
    )

    document = SimpleNamespace(
        id=document_id,
        application_id=uuid4(),
        document_type="payslip",
        original_filename="test_incorrect.pdf",
        status="review_required",
    )

    return review, document


def test_all_reviews_includes_document_and_salary_reviews(monkeypatch):
    salary_review, verification = create_salary_review()
    document_review, document = create_document_review()

    db = create_fake_db([salary_review, document_review])

    def fake_get(model, record_id):
        if model.__name__ == "VerificationResult":
            return verification

        if model.__name__ == "Document":
            return document

        return None

    db.get.side_effect = fake_get

    result = reviews_route.get_all_reviews(db=db)

    assert result["total_reviews"] == 2

    salary_result = next(
        item for item in result["reviews"]
        if item["review_type"] == "salary_verification"
    )

    document_result = next(
        item for item in result["reviews"]
        if item["review_type"] == "document_extraction"
    )

    assert salary_result["verification_id"] == str(verification.id)
    assert salary_result["overall_status"] == "review_required"

    assert document_result["document_id"] == str(document.id)
    assert document_result["document_filename"] == "test_incorrect.pdf"
    assert document_result["document_type"] == "payslip"
    assert document_result["document_status"] == "review_required"


def test_pending_reviews_includes_document_and_salary_reviews(monkeypatch):
    salary_review, verification = create_salary_review()
    document_review, document = create_document_review()

    db = create_fake_db([salary_review, document_review])

    def fake_get(model, record_id):
        if model.__name__ == "VerificationResult":
            return verification

        if model.__name__ == "Document":
            return document

        return None

    db.get.side_effect = fake_get

    result = reviews_route.get_pending_reviews(db=db)

    assert result["total_pending"] == 2

    review_types = {
        item["review_type"]
        for item in result["reviews"]
    }

    assert review_types == {
        "salary_verification",
        "document_extraction",
    }


def test_all_reviews_skips_missing_related_records():
    salary_review, _ = create_salary_review()
    document_review, _ = create_document_review()

    db = create_fake_db([salary_review, document_review])
    db.get.return_value = None

    result = reviews_route.get_all_reviews(db=db)

    assert result["total_reviews"] == 0
    assert result["reviews"] == []


def test_pending_reviews_skips_missing_related_records():
    salary_review, _ = create_salary_review()
    document_review, _ = create_document_review()

    db = create_fake_db([salary_review, document_review])
    db.get.return_value = None

    result = reviews_route.get_pending_reviews(db=db)

    assert result["total_pending"] == 0
    assert result["reviews"] == []

def test_completed_reviews_are_excluded_from_pending_queue():
    salary_review, verification = create_salary_review()
    document_review, document = create_document_review()

    salary_review.review_status = "completed"
    document_review.review_status = "pending"

    db = create_fake_db([salary_review, document_review])
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
        document_review
    ]

    def fake_get(model, record_id):
        if model.__name__ == "VerificationResult":
            return verification

        if model.__name__ == "Document":
            return document

        return None

    db.get.side_effect = fake_get

    all_result = reviews_route.get_all_reviews(db=db)
    pending_result = reviews_route.get_pending_reviews(db=db)

    assert all_result["total_reviews"] == 2
    assert pending_result["total_pending"] == 1

    assert pending_result["reviews"][0]["review_type"] == "document_extraction"


def test_assign_reviewer_successfully():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer=None,
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewerAssignmentRequest(
        assigned_reviewer="Prachi Jha",
        actor_name="Admin",
    )

    result = reviews_route.assign_reviewer(
        review_id=review_id,
        payload=payload,
        db=db,
    )

    assert result["assigned_reviewer"] == "Prachi Jha"
    assert result["previous_reviewer"] is None
    assert review_case.assigned_reviewer == "Prachi Jha"
    assert result["review_status"] == "pending"

    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(review_case)


def test_update_review_status_successfully():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewStatusUpdateRequest(
        review_status="in_review",
        actor_name="Prachi Jha",
        comments="Started document verification.",
    )

    result = reviews_route.update_review_status(
        review_id=review_id,
        payload=payload,
        db=db,
    )

    assert result["previous_status"] == "pending"
    assert result["new_status"] == "in_review"
    assert review_case.review_status == "in_review"

    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(review_case)


def test_submit_review_decision_successfully():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        review_status="in_review",
        assigned_reviewer="Prachi Jha",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewDecisionRequest(
        decision="rejected",
        actor_name="Prachi Jha",
        comments="Salary reconciliation failed.",
    )

    result = reviews_route.submit_review_decision(
        review_id=review_id,
        payload=payload,
        db=db,
    )

    assert result["decision"] == "rejected"
    assert result["review_status"] == "completed"
    assert result["reviewer_comments"] == "Salary reconciliation failed."

    assert review_case.decision == "rejected"
    assert review_case.review_status == "completed"

    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(review_case)


def test_get_review_history_successfully():
    review_id = uuid4()
    history_id = uuid4()

    review_case = SimpleNamespace(id=review_id)

    history_record = SimpleNamespace(
        id=history_id,
        actor_name="Prachi Jha",
        action_type="reviewer_assigned",
        previous_value=None,
        new_value="Prachi Jha",
        comments="Reviewer assignment updated.",
        created_at=None,
    )

    db = Mock()
    db.get.return_value = review_case

    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
        history_record
    ]

    result = reviews_route.get_review_history(
        review_id=review_id,
        db=db,
    )

    assert result["review_case_id"] == str(review_id)
    assert result["total_history_records"] == 1

    history = result["history"][0]

    assert history["history_id"] == str(history_id)
    assert history["actor_name"] == "Prachi Jha"
    assert history["action_type"] == "reviewer_assigned"
    assert history["new_value"] == "Prachi Jha"


def test_get_review_history_returns_empty_list():
    review_id = uuid4()

    review_case = SimpleNamespace(id=review_id)

    db = Mock()
    db.get.return_value = review_case

    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

    result = reviews_route.get_review_history(
        review_id=review_id,
        db=db,
    )

    assert result["total_history_records"] == 0
    assert result["history"] == []


import pytest
from fastapi import HTTPException


def test_assign_reviewer_rejects_completed_review():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer="Prachi Jha",
        review_status="completed",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewerAssignmentRequest(
        assigned_reviewer="Another Reviewer",
        actor_name="Admin",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "Cannot assign a completed review case."


def test_assign_same_reviewer_twice_is_rejected():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer="Prachi Jha",
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewerAssignmentRequest(
        assigned_reviewer="Prachi Jha",
        actor_name="Admin",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "This reviewer is already assigned."


def test_completed_review_status_cannot_be_modified():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        review_status="completed",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewStatusUpdateRequest(
        review_status="pending",
        actor_name="Admin",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.update_review_status(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "Completed review cases cannot be modified."


def test_decision_rejected_when_review_is_not_in_review():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        review_status="pending",
        assigned_reviewer="Prachi Jha",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewDecisionRequest(
        decision="approved",
        actor_name="Prachi Jha",
        comments="Documents verified.",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == (
        "Review case must be in_review before submitting a decision."
    )


def test_decision_rejected_without_assigned_reviewer():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        review_status="in_review",
        assigned_reviewer=None,
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewDecisionRequest(
        decision="approved",
        actor_name="Prachi Jha",
        comments="Documents verified.",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == (
        "Assign a reviewer before submitting a decision."
    )


def test_decision_rejected_with_empty_comments():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        review_status="in_review",
        assigned_reviewer="Prachi Jha",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewDecisionRequest(
        decision="approved",
        actor_name="Prachi Jha",
        comments="   ",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == (
        "Actor name and comments cannot be empty."
    )


def test_assign_reviewer_returns_404_for_missing_review():
    review_id = uuid4()

    db = Mock()
    db.get.return_value = None

    payload = ReviewerAssignmentRequest(
        assigned_reviewer="Prachi Jha",
        actor_name="Admin",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 404
    assert exc.value.detail == "Review case not found."


def test_update_status_returns_404_for_missing_review():
    review_id = uuid4()

    db = Mock()
    db.get.return_value = None

    payload = ReviewStatusUpdateRequest(
        review_status="in_review",
        actor_name="Admin",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.update_review_status(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 404
    assert exc.value.detail == "Review case not found."


def test_submit_decision_returns_404_for_missing_review():
    review_id = uuid4()

    db = Mock()
    db.get.return_value = None

    payload = ReviewDecisionRequest(
        decision="approved",
        actor_name="Prachi Jha",
        comments="Documents verified.",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 404
    assert exc.value.detail == "Review case not found."


def test_get_history_returns_404_for_missing_review():
    review_id = uuid4()

    db = Mock()
    db.get.return_value = None

    with pytest.raises(HTTPException) as exc:
        reviews_route.get_review_history(
            review_id=review_id,
            db=db,
        )

    assert exc.value.status_code == 404
    assert exc.value.detail == "Review case not found."


def test_assign_reviewer_rolls_back_on_database_error():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer=None,
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case
    db.commit.side_effect = SQLAlchemyError("Database failure")

    payload = ReviewerAssignmentRequest(
        assigned_reviewer="Prachi Jha",
        actor_name="Admin",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 500
    assert exc.value.detail == "Could not assign reviewer."
    db.rollback.assert_called_once()


def test_update_status_rolls_back_on_database_error():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case
    db.commit.side_effect = SQLAlchemyError("Database failure")

    payload = ReviewStatusUpdateRequest(
        review_status="in_review",
        actor_name="Prachi Jha",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.update_review_status(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 500
    assert exc.value.detail == "Could not update review status."
    db.rollback.assert_called_once()


def test_submit_decision_rolls_back_on_database_error():
    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        review_status="in_review",
        assigned_reviewer="Prachi Jha",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case
    db.commit.side_effect = SQLAlchemyError("Database failure")

    payload = ReviewDecisionRequest(
        decision="approved",
        actor_name="Prachi Jha",
        comments="Documents verified.",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_id,
            payload=payload,
            db=db,
        )

    assert exc.value.status_code == 500
    assert exc.value.detail == "Could not submit review decision."
    db.rollback.assert_called_once()
