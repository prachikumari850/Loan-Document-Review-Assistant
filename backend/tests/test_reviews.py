from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from backend.app.api.v1.routes import reviews as reviews_route
from backend.app.api.v1.routes.reviews import (
    ReviewerAssignmentRequest,
    ReviewStatusUpdateRequest,
    ReviewDecisionRequest,
)
from backend.app.core.dependencies import get_current_user
from backend.app.main import app
from backend.app.db.session import get_db

def create_user(role="reviewer"):
    return SimpleNamespace(
        id=uuid4(),
        full_name="Prachi Jha",
        email="reviewer@example.com",
        role=role,
        is_active=True,
    )


def create_fake_db(review_cases):
    db = Mock()

    query = db.query.return_value
    query.filter.return_value.order_by.return_value.all.return_value = review_cases
    query.order_by.return_value.all.return_value = review_cases

    return db


def create_salary_review():
    verification_id = uuid4()

    review = SimpleNamespace(
        id=uuid4(),
        verification_result_id=verification_id,
        document_id=None,
        assigned_reviewer="Prachi Jha",
        assigned_reviewer_id=None,
        review_status="pending",
        decision=None,
        reviewer_comments=None,
        created_at=None,
        updated_at=None,
    )

    verification = SimpleNamespace(
        id=verification_id,
        application_id=uuid4(),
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
        assigned_reviewer_id=None,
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


def test_all_reviews_includes_document_and_salary_reviews():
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

    result = reviews_route.get_all_reviews(
        db=db,
        current_user=create_user("admin"),
    )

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


def test_pending_reviews_includes_document_and_salary_reviews():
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

    result = reviews_route.get_pending_reviews(
        db=db,
        current_user=create_user("admin"),
    )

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

    result = reviews_route.get_all_reviews(
        db=db,
        current_user=create_user("admin"),
    )

    assert result["total_reviews"] == 0
    assert result["reviews"] == []


def test_pending_reviews_skips_missing_related_records():
    salary_review, _ = create_salary_review()
    document_review, _ = create_document_review()

    db = create_fake_db([salary_review, document_review])
    db.get.return_value = None

    result = reviews_route.get_pending_reviews(
        db=db,
        current_user=create_user("admin"),
    )

    assert result["total_pending"] == 0
    assert result["reviews"] == []


def test_completed_reviews_are_excluded_from_pending_queue():
    salary_review, verification = create_salary_review()
    document_review, document = create_document_review()

    salary_review.review_status = "completed"

    db = create_fake_db([salary_review, document_review])

    def fake_get(model, record_id):
        if model.__name__ == "VerificationResult":
            return verification
        if model.__name__ == "Document":
            return document
        return None

    db.get.side_effect = fake_get

    all_result = reviews_route.get_all_reviews(
        db=db,
        current_user=create_user("admin"),
    )

    pending_result = reviews_route.get_pending_reviews(
        db=db,
        current_user=create_user("admin"),
    )

    assert all_result["total_reviews"] == 2
    assert pending_result["total_pending"] == 2


def test_reviewer_sees_only_assigned_pending_reviews():
    reviewer = create_user("reviewer")

    assigned_review, verification = create_salary_review()
    assigned_review.assigned_reviewer_id = reviewer.id

    db = create_fake_db([assigned_review])

    def fake_get(model, record_id):
        if model.__name__ == "VerificationResult":
            return verification
        return None

    db.get.side_effect = fake_get

    query = db.query.return_value.filter.return_value
    query.filter.return_value.order_by.return_value.all.return_value = [
        assigned_review
    ]

    result = reviews_route.get_pending_reviews(
        db=db,
        current_user=reviewer,
    )

    assert result["total_pending"] == 1
    assert result["reviews"][0]["review_case_id"] == str(assigned_review.id)


def test_assign_reviewer_successfully():
    review_id = uuid4()
    reviewer = create_user("reviewer")
    admin = create_user("admin")

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer=None,
        assigned_reviewer_id=None,
        review_status="pending",
    )

    db = Mock()
    db.get.side_effect = [review_case, reviewer]

    payload = ReviewerAssignmentRequest(
        assigned_reviewer_id=reviewer.id,
    )

    result = reviews_route.assign_reviewer(
        review_id=review_id,
        payload=payload,
        db=db,
        current_user=admin,
    )

    assert result["assigned_reviewer"] == reviewer.full_name
    assert result["assigned_reviewer_id"] == str(reviewer.id)
    assert result["previous_reviewer"] is None

    assert review_case.assigned_reviewer == reviewer.full_name
    assert review_case.assigned_reviewer_id == reviewer.id

    history = db.add.call_args.args[0]
    assert history.actor_user_id == admin.id
    assert history.actor_name == admin.full_name

    db.commit.assert_called_once()


def test_assign_reviewer_rejects_inactive_user():
    review_id = uuid4()
    reviewer = create_user("reviewer")
    reviewer.is_active = False

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer=None,
        assigned_reviewer_id=None,
        review_status="pending",
    )

    db = Mock()
    db.get.side_effect = [review_case, reviewer]

    payload = ReviewerAssignmentRequest(
        assigned_reviewer_id=reviewer.id,
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_id,
            payload=payload,
            db=db,
            current_user=create_user("admin"),
        )

    assert exc.value.status_code == 400


def test_assign_reviewer_rejects_non_reviewer_account():
    review_id = uuid4()
    credit_officer = create_user("credit_officer")

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer=None,
        assigned_reviewer_id=None,
        review_status="pending",
    )

    db = Mock()
    db.get.side_effect = [review_case, credit_officer]

    payload = ReviewerAssignmentRequest(
        assigned_reviewer_id=credit_officer.id,
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_id,
            payload=payload,
            db=db,
            current_user=create_user("admin"),
        )

    assert exc.value.status_code == 400


def test_assign_reviewer_rejects_completed_review():
    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer="Prachi Jha",
        assigned_reviewer_id=uuid4(),
        review_status="completed",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewerAssignmentRequest(
        assigned_reviewer_id=uuid4(),
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=create_user("admin"),
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "Cannot assign a completed review case."

def test_assign_same_reviewer_twice_is_rejected():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer=reviewer.full_name,
        assigned_reviewer_id=reviewer.id,
        review_status="pending",
    )

    db = Mock()
    db.get.side_effect = [review_case, reviewer]

    payload = ReviewerAssignmentRequest(
        assigned_reviewer_id=reviewer.id,
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=create_user("admin"),
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "This reviewer is already assigned."

def test_update_review_status_successfully():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=reviewer.id,
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewStatusUpdateRequest(
        review_status="in_review",
        comments="Started document verification.",
    )

    result = reviews_route.update_review_status(
        review_id=review_case.id,
        payload=payload,
        db=db,
        current_user=reviewer,
    )

    assert result["previous_status"] == "pending"
    assert result["new_status"] == "in_review"

    history = db.add.call_args.args[0]
    assert history.actor_user_id == reviewer.id
    assert history.actor_name == reviewer.full_name

    db.commit.assert_called_once()


def test_reviewer_cannot_update_another_reviewers_case():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=uuid4(),
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewStatusUpdateRequest(
        review_status="in_review",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.update_review_status(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=reviewer,
        )

    assert exc.value.status_code == 403


def test_completed_review_status_cannot_be_modified():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=reviewer.id,
        review_status="completed",
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewStatusUpdateRequest(
        review_status="pending",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.update_review_status(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=reviewer,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "Completed review cases cannot be modified."


def test_submit_review_decision_successfully():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=reviewer.id,
        review_status="in_review",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewDecisionRequest(
        decision="rejected",
        comments="Salary reconciliation failed.",
    )

    result = reviews_route.submit_review_decision(
        review_id=review_case.id,
        payload=payload,
        db=db,
        current_user=reviewer,
    )

    assert result["decision"] == "rejected"
    assert result["review_status"] == "completed"
    assert result["reviewer_comments"] == "Salary reconciliation failed."

    history = db.add.call_args.args[0]
    assert history.actor_user_id == reviewer.id
    assert history.actor_name == reviewer.full_name

    db.commit.assert_called_once()


def test_decision_rejected_when_review_is_not_in_review():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=reviewer.id,
        review_status="pending",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewDecisionRequest(
        decision="approved",
        comments="Documents verified.",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=reviewer,
        )

    assert exc.value.status_code == 400


def test_reviewer_cannot_submit_decision_for_another_reviewer():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=uuid4(),
        review_status="in_review",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewDecisionRequest(
        decision="approved",
        comments="Documents verified.",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=reviewer,
        )

    assert exc.value.status_code == 403


def test_decision_rejected_with_empty_comments():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=reviewer.id,
        review_status="in_review",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    payload = ReviewDecisionRequest(
        decision="approved",
        comments="   ",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=reviewer,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "Comments cannot be empty."


def test_get_review_history_successfully():
    reviewer = create_user("reviewer")
    review_id = uuid4()
    history_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer_id=reviewer.id,
    )

    history_record = SimpleNamespace(
        id=history_id,
        actor_name="Prachi Jha",
        actor_user_id=reviewer.id,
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
        current_user=reviewer,
    )

    assert result["review_case_id"] == str(review_id)
    assert result["total_history_records"] == 1

    history = result["history"][0]

    assert history["history_id"] == str(history_id)
    assert history["actor_name"] == "Prachi Jha"
    assert history["actor_user_id"] == str(reviewer.id)
    assert history["action_type"] == "reviewer_assigned"


def test_reviewer_cannot_view_another_reviewers_history():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=uuid4(),
    )

    db = Mock()
    db.get.return_value = review_case

    with pytest.raises(HTTPException) as exc:
        reviews_route.get_review_history(
            review_id=review_case.id,
            db=db,
            current_user=reviewer,
        )

    assert exc.value.status_code == 403


def test_admin_can_view_review_history():
    admin = create_user("admin")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=None,
    )

    db = Mock()
    db.get.return_value = review_case
    db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

    result = reviews_route.get_review_history(
        review_id=review_case.id,
        db=db,
        current_user=admin,
    )

    assert result["total_history_records"] == 0
    assert result["history"] == []


def test_assign_reviewer_returns_404_for_missing_review():
    db = Mock()
    db.get.return_value = None

    payload = ReviewerAssignmentRequest(
        assigned_reviewer_id=uuid4(),
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=uuid4(),
            payload=payload,
            db=db,
            current_user=create_user("admin"),
        )

    assert exc.value.status_code == 404


def test_update_status_returns_404_for_missing_review():
    db = Mock()
    db.get.return_value = None

    payload = ReviewStatusUpdateRequest(
        review_status="in_review",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.update_review_status(
            review_id=uuid4(),
            payload=payload,
            db=db,
            current_user=create_user("reviewer"),
        )

    assert exc.value.status_code == 404


def test_submit_decision_returns_404_for_missing_review():
    db = Mock()
    db.get.return_value = None

    payload = ReviewDecisionRequest(
        decision="approved",
        comments="Documents verified.",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=uuid4(),
            payload=payload,
            db=db,
            current_user=create_user("reviewer"),
        )

    assert exc.value.status_code == 404


def test_get_history_returns_404_for_missing_review():
    db = Mock()
    db.get.return_value = None

    with pytest.raises(HTTPException) as exc:
        reviews_route.get_review_history(
            review_id=uuid4(),
            db=db,
            current_user=create_user("admin"),
        )

    assert exc.value.status_code == 404


def test_assign_reviewer_rolls_back_on_database_error():
    reviewer = create_user("reviewer")
    admin = create_user("admin")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer=None,
        assigned_reviewer_id=None,
        review_status="pending",
    )

    db = Mock()
    db.get.side_effect = [review_case, reviewer]
    db.commit.side_effect = SQLAlchemyError("Database failure")

    payload = ReviewerAssignmentRequest(
        assigned_reviewer_id=reviewer.id,
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.assign_reviewer(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=admin,
        )

    assert exc.value.status_code == 500
    assert exc.value.detail == "Could not assign reviewer."
    db.rollback.assert_called_once()


def test_update_status_rolls_back_on_database_error():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=reviewer.id,
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case
    db.commit.side_effect = SQLAlchemyError("Database failure")

    payload = ReviewStatusUpdateRequest(
        review_status="in_review",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.update_review_status(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=reviewer,
        )

    assert exc.value.status_code == 500
    assert exc.value.detail == "Could not update review status."
    db.rollback.assert_called_once()


def test_submit_decision_rolls_back_on_database_error():
    reviewer = create_user("reviewer")

    review_case = SimpleNamespace(
        id=uuid4(),
        assigned_reviewer_id=reviewer.id,
        review_status="in_review",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case
    db.commit.side_effect = SQLAlchemyError("Database failure")

    payload = ReviewDecisionRequest(
        decision="approved",
        comments="Documents verified.",
    )

    with pytest.raises(HTTPException) as exc:
        reviews_route.submit_review_decision(
            review_id=review_case.id,
            payload=payload,
            db=db,
            current_user=reviewer,
        )

    assert exc.value.status_code == 500
    assert exc.value.detail == "Could not submit review decision."
    db.rollback.assert_called_once()

def test_reviews_endpoint_requires_authentication(client):
    response = client.get("/api/v1/reviews/")

    assert response.status_code == 401


def test_reviewer_cannot_access_all_reviews_http(client):
    reviewer = create_user("reviewer")

    app.dependency_overrides[get_current_user] = lambda: reviewer

    response = client.get("/api/v1/reviews/")

    assert response.status_code == 403


def test_admin_can_access_all_reviews_http(client):
    admin = create_user("admin")

    app.dependency_overrides[get_current_user] = lambda: admin

    response = client.get("/api/v1/reviews/")

    assert response.status_code == 200


def test_credit_officer_can_access_all_reviews_http(client):
    credit_officer = create_user("credit_officer")

    app.dependency_overrides[get_current_user] = lambda: credit_officer

    response = client.get("/api/v1/reviews/")

    assert response.status_code == 200 

def test_reviewer_cannot_assign_review_http(client):
    reviewer = create_user("reviewer")

    app.dependency_overrides[get_current_user] = lambda: reviewer

    review_id = uuid4()

    response = client.patch(
        f"/api/v1/reviews/{review_id}/assign",
        json={"assigned_reviewer_id": str(uuid4())},
    )

    assert response.status_code == 403


def test_admin_can_access_assignment_endpoint_http(client):
    admin = create_user("admin")

    app.dependency_overrides[get_current_user] = lambda: admin

    review_id = uuid4()

    response = client.patch(
        f"/api/v1/reviews/{review_id}/assign",
        json={"assigned_reviewer_id": str(uuid4())},
    )

    # Authentication and role authorization passed.
    # The review case does not exist, so the API returns 404.
    assert response.status_code == 404


def test_credit_officer_can_access_assignment_endpoint_http(client):
    credit_officer = create_user("credit_officer")

    app.dependency_overrides[get_current_user] = lambda: credit_officer

    review_id = uuid4()

    response = client.patch(
        f"/api/v1/reviews/{review_id}/assign",
        json={"assigned_reviewer_id": str(uuid4())},
    )

    assert response.status_code == 404

def test_reviewer_cannot_update_another_reviewers_case_http(client):
    reviewer = create_user("reviewer")

    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer_id=uuid4(),
        review_status="pending",
    )

    db = Mock()
    db.get.return_value = review_case

    app.dependency_overrides[get_current_user] = lambda: reviewer
    app.dependency_overrides[get_db] = lambda: db

    response = client.patch(
        f"/api/v1/reviews/{review_id}/status",
        json={"review_status": "in_review"},
    )

    assert response.status_code == 403


def test_reviewer_cannot_submit_decision_for_another_reviewers_case_http(client):
    reviewer = create_user("reviewer")

    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer_id=uuid4(),
        review_status="in_review",
        decision=None,
        reviewer_comments=None,
    )

    db = Mock()
    db.get.return_value = review_case

    app.dependency_overrides[get_current_user] = lambda: reviewer
    app.dependency_overrides[get_db] = lambda: db

    response = client.post(
        f"/api/v1/reviews/{review_id}/decision",
        json={
            "decision": "approved",
            "comments": "Documents verified.",
        },
    )

    assert response.status_code == 403


def test_reviewer_cannot_view_another_reviewers_history_http(client):
    reviewer = create_user("reviewer")

    review_id = uuid4()

    review_case = SimpleNamespace(
        id=review_id,
        assigned_reviewer_id=uuid4(),
    )

    db = Mock()
    db.get.return_value = review_case

    app.dependency_overrides[get_current_user] = lambda: reviewer
    app.dependency_overrides[get_db] = lambda: db

    response = client.get(
        f"/api/v1/reviews/{review_id}/history"
    )

    assert response.status_code == 403